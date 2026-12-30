import { describe, expect, it, vi } from 'vitest'
import { ConnectionError, createHttpApi, type Separation } from './client'

const separation: Separation = {
  id: 'abc',
  status: 'queued',
  stems: [],
  background: null,
  error: null,
}

function respondingWith(body: unknown, status = 200) {
  return vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify(body), { status }))
}

describe('createHttpApi', () => {
  it('uploads the file as multipart form data', async () => {
    const fetcher = respondingWith(separation, 202)
    const file = new File(['audio'], 'song.mp3')

    const result = await createHttpApi(fetcher).upload(file)

    const [url, init] = fetcher.mock.calls[0]
    expect(url).toBe('/separations')
    expect(init).toMatchObject({ method: 'POST' })
    expect((init as RequestInit).body).toBeInstanceOf(FormData)
    expect(((init as RequestInit).body as FormData).get('file')).toBe(file)
    expect(result).toEqual(separation)
  })

  it('fetches a separation by id', async () => {
    const fetcher = respondingWith(separation)

    const result = await createHttpApi(fetcher).get('abc')

    expect(fetcher).toHaveBeenCalledWith('/separations/abc')
    expect(result).toEqual(separation)
  })

  it('rejects when the server answers with an error', async () => {
    const failure = createHttpApi(respondingWith({}, 500)).get('abc')

    await expect(failure).rejects.toThrow('Request failed: 500')
    await expect(failure).rejects.not.toBeInstanceOf(ConnectionError)
  })

  it('says to upload again when the server does not know the song', async () => {
    const failure = createHttpApi(respondingWith({}, 404)).get('nope')

    await expect(failure).rejects.toThrow(
      'This song is no longer on the server. Please upload it again.',
    )
    await expect(failure).rejects.not.toBeInstanceOf(ConnectionError)
  })

  it.each([502, 503, 504])('reports a lost connection on a %s', async (status) => {
    const failure = createHttpApi(respondingWith({}, status)).get('abc')

    await expect(failure).rejects.toBeInstanceOf(ConnectionError)
  })

  it('reports a lost connection when the request does not get through', async () => {
    const fetcher = vi.fn<typeof fetch>().mockRejectedValue(new TypeError('Failed to fetch'))

    await expect(createHttpApi(fetcher).get('abc')).rejects.toBeInstanceOf(ConnectionError)
  })

  it('reports a lost connection when the answer is cut off', async () => {
    const body = new ReadableStream({ start: (stream) => stream.error(new TypeError('cut')) })
    const fetcher = vi.fn<typeof fetch>().mockResolvedValue(new Response(body))

    await expect(createHttpApi(fetcher).get('abc')).rejects.toBeInstanceOf(ConnectionError)
  })

  it('builds stem urls', () => {
    expect(createHttpApi(respondingWith(null)).stemUrl('abc', 'guitar')).toBe(
      '/separations/abc/stems/guitar',
    )
  })

  it('fetches the tab of a stem', async () => {
    const queued = { stem: 'guitar_1', status: 'queued', error: null, tab: null }
    const fetcher = respondingWith(queued)

    const result = await createHttpApi(fetcher).getTab('abc', 'guitar_1')

    expect(fetcher).toHaveBeenCalledWith('/separations/abc/tabs/guitar_1')
    expect(result).toEqual(queued)
  })

  it('asks for the tab of a stem to be written', async () => {
    const queued = { stem: 'bass', status: 'queued', error: null, tab: null }
    const fetcher = respondingWith(queued, 202)

    const result = await createHttpApi(fetcher).askTab('abc', 'bass')

    expect(fetcher).toHaveBeenCalledWith('/separations/abc/tabs/bass', { method: 'POST' })
    expect(result).toEqual(queued)
  })
})
