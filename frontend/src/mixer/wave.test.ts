import { describe, expect, it } from 'vitest'
import { openWave } from './wave'

const text = (value: string) => new TextEncoder().encode(value)

function chunk(name: string, body: Uint8Array): Uint8Array[] {
  return [text(name), new Uint8Array(new Uint32Array([body.length]).buffer), body]
}

function wav(samples: number[], { encoding = 1, bits = 16, extra = false } = {}): Blob {
  const format = new DataView(new ArrayBuffer(16))
  format.setUint16(0, encoding, true)
  format.setUint16(2, 2, true)
  format.setUint32(4, 44100, true)
  format.setUint16(14, bits, true)
  return new Blob(
    [
      ...chunk('RIFF', text('WAVE')),
      ...chunk('fmt ', new Uint8Array(format.buffer)),
      ...(extra ? chunk('LIST', text('some words')) : []),
      ...chunk('data', new Uint8Array(new Int16Array(samples).buffer)),
    ].map((part) => new Uint8Array(part)),
  )
}

describe('openWave', () => {
  it('knows the rate, channels and length', async () => {
    expect(await openWave(wav([1, 2, 3, 4, 5, 6]))).toMatchObject({
      rate: 44100,
      channels: 2,
      frames: 3,
    })
  })

  it('reads a piece as one list of samples per channel', async () => {
    const wave = await openWave(wav([0, 0, 16384, -16384, 32767, -32768, 0, 0]))

    const [left, right] = await wave.read(1, 2)

    expect([...left]).toEqual([0.5, 32767 / 32768])
    expect([...right]).toEqual([-0.5, -1])
  })

  it('stops at the end of the song', async () => {
    const wave = await openWave(wav([1, 2, 3, 4]))

    expect((await wave.read(1, 100))[0]).toHaveLength(1)
    expect((await wave.read(2, 100))[0]).toHaveLength(0)
  })

  it('skips the parts that are not audio', async () => {
    const wave = await openWave(wav([16384, 0], { extra: true }))

    expect((await wave.read(0, 1))[0][0]).toBe(0.5)
  })

  it.each([
    ['compressed audio', wav([0, 0], { encoding: 3 })],
    ['24 bit audio', wav([0, 0], { bits: 24 })],
    ['another kind of file', new Blob(['<!doctype html><html><body>not a song</body></html>'])],
    ['an empty file', new Blob([])],
  ])('refuses %s', async (_, file) => {
    await expect(openWave(file)).rejects.toThrow('not a 16-bit WAV')
  })
})
