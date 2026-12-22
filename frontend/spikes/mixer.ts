type Player = {
  outputs: AudioNode[]
  play(): Promise<void>
  pause(): Promise<void>
  seek(time: number): Promise<void>
  times(): number[]
  duration: number
}

type Separation = { id: string; stems: string[]; background: string | null }

const DOWNLOADS = 3

const params = new URLSearchParams(location.search)
const context = new AudioContext({ sampleRate: 44100 })

async function eachLimited<T, R>(items: T[], limit: number, work: (item: T) => Promise<R>) {
  const results: R[] = []
  let next = 0
  async function worker() {
    while (next < items.length) {
      const index = next++
      results[index] = await work(items[index])
    }
  }
  await Promise.all(Array.from({ length: limit }, worker))
  return results
}

const happens = (element: HTMLAudioElement, event: string) =>
  new Promise((resolve) => element.addEventListener(event, resolve, { once: true }))

async function elementPlayer(urls: string[], waitForSeek: boolean): Promise<Player> {
  const elements = urls.map((url) => {
    const element = new Audio()
    element.preload = 'auto'
    element.src = url
    return element
  })
  await Promise.all(elements.map((element) => happens(element, 'canplay')))
  const play = async () => {
    await Promise.all(elements.map((element) => element.play()))
  }
  const pause = async () => elements.forEach((element) => element.pause())
  return {
    outputs: elements.map((element) => context.createMediaElementSource(element)),
    play,
    pause,
    async seek(time) {
      const playing = !elements[0].paused
      if (waitForSeek) await pause()
      const seeked = elements.map((element) => happens(element, 'seeked'))
      elements.forEach((element) => {
        element.currentTime = time
      })
      if (waitForSeek) {
        await Promise.all(seeked)
        if (playing) await play()
      }
    },
    times: () => elements.map((element) => element.currentTime),
    duration: elements[0].duration,
  }
}

async function download(url: string): Promise<Blob> {
  return (await fetch(url)).blob()
}

async function blobPlayer(urls: string[], waitForSeek: boolean): Promise<Player> {
  const blobs = await eachLimited(urls, DOWNLOADS, download)
  return elementPlayer(blobs.map((blob) => URL.createObjectURL(blob)), waitForSeek)
}

async function bufferPlayer(urls: string[]): Promise<Player> {
  const buffers = await eachLimited(urls, DOWNLOADS, async (url) =>
    context.decodeAudioData(await (await fetch(url)).arrayBuffer()),
  )
  const outputs = buffers.map(() => context.createGain())
  let sources: AudioBufferSourceNode[] = []
  let offset = 0
  let startedAt: number | null = null
  const now = () => (startedAt === null ? offset : offset + Math.max(0, context.currentTime - startedAt))

  async function play() {
    startedAt = context.currentTime + 0.05
    sources = buffers.map((buffer, index) => {
      const source = context.createBufferSource()
      source.buffer = buffer
      source.connect(outputs[index])
      source.start(startedAt!, offset)
      return source
    })
  }
  async function pause() {
    offset = now()
    startedAt = null
    sources.forEach((source) => source.stop())
    sources = []
  }
  return {
    outputs,
    play,
    pause,
    async seek(time) {
      const playing = startedAt !== null
      if (playing) await pause()
      offset = time
      if (playing) await play()
    },
    times: () => buffers.map(now),
    duration: buffers[0].duration,
  }
}

type Wave = { samples: Blob; channels: number; rate: number; frames: number }

async function openWave(file: Blob): Promise<Wave> {
  const head = new DataView(await file.slice(0, 4096).arrayBuffer())
  let at = 12
  let channels = 0
  let rate = 0
  while (head.getUint32(at) !== 0x64617461) {
    if (head.getUint32(at) === 0x666d7420) {
      channels = head.getUint16(at + 10, true)
      rate = head.getUint32(at + 12, true)
    }
    at += 8 + head.getUint32(at + 4, true)
  }
  const samples = file.slice(at + 8, at + 8 + head.getUint32(at + 4, true))
  return { samples, channels, rate, frames: samples.size / (2 * channels) }
}

async function readWave({ samples, channels, rate }: Wave, frame: number, count: number) {
  const width = 2 * channels
  const bytes = await samples.slice(frame * width, (frame + count) * width).arrayBuffer()
  const values = new Int16Array(bytes)
  const buffer = context.createBuffer(channels, count, rate)
  for (let channel = 0; channel < channels; channel++) {
    const target = buffer.getChannelData(channel)
    for (let index = channel, to = 0; index < values.length; index += channels, to++) {
      target[to] = values[index] / 32768
    }
  }
  return buffer
}

const CHUNK_SECONDS = 1
const AHEAD_SECONDS = 4

async function chunkPlayer(urls: string[]): Promise<Player> {
  const waves = await eachLimited(urls, DOWNLOADS, async (url) => openWave(await download(url)))
  const outputs = waves.map(() => context.createGain())
  const { rate, frames } = waves[0]
  const duration = frames / rate
  type Run = { from: number; startedAt: number; next: number; sources: AudioBufferSourceNode[] }
  let run: Run | null = null
  let offset = 0
  let filling = false

  const read = (from: number, index: number) => {
    const frame = Math.round(from * rate) + index * CHUNK_SECONDS * rate
    return Promise.all(waves.map((wave) => readWave(wave, frame, CHUNK_SECONDS * rate)))
  }
  function schedule(current: Run, index: number, buffers: AudioBuffer[]) {
    buffers.forEach((buffer, track) => {
      const source = context.createBufferSource()
      source.buffer = buffer
      source.connect(outputs[track])
      source.start(current.startedAt + index * CHUNK_SECONDS)
      source.onended = () => current.sources.splice(current.sources.indexOf(source), 1)
      current.sources.push(source)
    })
  }
  async function fill() {
    if (filling || run === null) return
    filling = true
    const current = run
    while (
      current === run &&
      current.from + current.next * CHUNK_SECONDS < duration &&
      current.startedAt + current.next * CHUNK_SECONDS < context.currentTime + AHEAD_SECONDS
    ) {
      const index = current.next++
      const buffers = await read(current.from, index)
      if (current === run) schedule(current, index, buffers)
    }
    filling = false
    if (current !== run) await fill()
  }
  const now = () =>
    run === null
      ? offset
      : Math.min(duration, run.from + Math.max(0, context.currentTime - run.startedAt))

  async function play() {
    const from = offset
    const first = await read(from, 0)
    const started: Run = { from, startedAt: context.currentTime + 0.05, next: 1, sources: [] }
    run = started
    schedule(started, 0, first)
    void fill()
  }
  async function pause() {
    offset = now()
    const stopped = run?.sources ?? []
    run = null
    for (const source of [...stopped]) source.stop()
  }
  setInterval(() => void fill(), 500)
  return {
    outputs,
    play,
    pause,
    async seek(time) {
      const playing = run !== null
      if (playing) await pause()
      offset = time
      if (playing) await play()
    },
    times: () => waves.map(now),
    duration,
  }
}

const PLAYERS: Record<string, (urls: string[]) => Promise<Player>> = {
  stream: (urls) => elementPlayer(urls, false),
  blob: (urls) => blobPlayer(urls, false),
  'blob-wait': (urls) => blobPlayer(urls, true),
  buffer: bufferPlayer,
  chunks: chunkPlayer,
}

const id = params.get('separation')
const kind = params.get('player') ?? 'chunks'
const report = document.querySelector<HTMLElement>('#report')!

document.querySelector('#players')!.innerHTML = Object.keys(PLAYERS)
  .map((name) => `<a href="?separation=${id}&player=${name}">${name === kind ? `<b>${name}</b>` : name}</a>`)
  .join(' | ')

const separation: Separation = await (await fetch(`/separations/${id}`)).json()
const tracks = [...separation.stems, separation.background].filter((stem) => stem !== null)
const began = performance.now()
const player = await PLAYERS[kind](tracks.map((stem) => `/separations/${id}/stems/${stem}`))
const readyMs = Math.round(performance.now() - began)
const speakers = context.createGain()
player.outputs.forEach((output) => output.connect(speakers))
speakers.connect(context.destination)

function on(button: string, action: () => Promise<void>) {
  const element = document.querySelector<HTMLButtonElement>(button)!
  element.disabled = false
  element.addEventListener('click', async () => {
    await context.resume()
    await action()
  })
}

on('#play', player.play)
on('#pause', player.pause)
on('#jump', () => player.seek(player.duration / 2))

setInterval(() => {
  const times = player.times()
  const spread = (Math.max(...times) - Math.min(...times)) * 1000
  report.textContent = [
    `ready after ${readyMs} ms`,
    `apart: ${spread.toFixed(0)} ms`,
    ...tracks.map((track, index) => `${track.padEnd(12)}${times[index].toFixed(3)}`),
  ].join('\n')
}, 200)

Object.assign(window, { spike: { player, context, speakers, readyMs } })
