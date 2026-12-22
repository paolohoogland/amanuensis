export type Wave = {
  rate: number
  channels: number
  frames: number
  read(frame: number, count: number): Promise<Float32Array<ArrayBuffer>[]>
}

const HEADER_BYTES = 4096
const RIFF_BYTES = 12
const CHUNK_HEADER_BYTES = 8
const PCM = 1
const FULL_SCALE = 32768

export async function openWave(file: Blob): Promise<Wave> {
  const { rate, channels, start, size } = readHeader(
    new DataView(await file.slice(0, HEADER_BYTES).arrayBuffer()),
  )
  const samples = file.slice(start, start + size)
  const frameBytes = 2 * channels
  return {
    rate,
    channels,
    frames: Math.floor(samples.size / frameBytes),
    async read(frame, count) {
      const piece = samples.slice(frame * frameBytes, (frame + count) * frameBytes)
      return splitChannels(new Int16Array(await piece.arrayBuffer()), channels)
    },
  }
}

function readHeader(header: DataView) {
  let format: { rate: number; channels: number } | null = null
  let at = RIFF_BYTES
  while (at + CHUNK_HEADER_BYTES <= header.byteLength) {
    const name = String.fromCharCode(...new Uint8Array(header.buffer, at, 4))
    const size = header.getUint32(at + 4, true)
    const body = at + CHUNK_HEADER_BYTES
    if (name === 'fmt ' && isPcm16(header, body)) {
      format = { channels: header.getUint16(body + 2, true), rate: header.getUint32(body + 4, true) }
    }
    if (name === 'data' && format !== null) {
      return { ...format, start: body, size }
    }
    at = body + size
  }
  throw new Error('This stem is not a 16-bit WAV file')
}

function isPcm16(header: DataView, format: number): boolean {
  return header.getUint16(format, true) === PCM && header.getUint16(format + 14, true) === 16
}

function splitChannels(samples: Int16Array, channels: number): Float32Array<ArrayBuffer>[] {
  return Array.from({ length: channels }, (_, channel) =>
    new Float32Array(samples.length / channels).map(
      (_, frame) => samples[frame * channels + channel] / FULL_SCALE,
    ),
  )
}
