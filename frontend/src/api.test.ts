import { describe, expect, it, vi } from 'vitest'
import { createHttpApi, type Separation } from './api'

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
    const fetcher = respondingWith({ detail: 'Unknown separation' }, 404)

    await expect(createHttpApi(fetcher).get('nope')).rejects.toThrow('404')
  })

  it('builds stem urls', () => {
    expect(createHttpApi(respondingWith(null)).stemUrl('abc', 'guitar')).toBe(
      '/separations/abc/stems/guitar',
    )
  })

  it('requests a transcription of a stem', async () => {
    const fetcher = respondingWith({ stem: 'bass', status: 'queued', notes: [], error: null }, 202)

    const result = await createHttpApi(fetcher).transcribe('abc', 'bass')

    expect(fetcher).toHaveBeenCalledWith('/separations/abc/transcriptions/bass', { method: 'POST' })
    expect(result.status).toBe('queued')
  })

  it('fetches a transcription', async () => {
    const fetcher = respondingWith({ stem: 'bass', status: 'done', notes: [], error: null })

    await createHttpApi(fetcher).getTranscription('abc', 'bass')

    expect(fetcher).toHaveBeenCalledWith('/separations/abc/transcriptions/bass')
  })

  it('builds midi urls', () => {
    expect(createHttpApi(respondingWith(null)).midiUrl('abc', 'guitar_1')).toBe(
      '/separations/abc/transcriptions/guitar_1/midi',
    )
  })

  it('fetches the tab of a stem', async () => {
    const queued = { stem: 'guitar_1', status: 'queued', error: null, tab: null }
    const fetcher = respondingWith(queued)

    const result = await createHttpApi(fetcher).getTab('abc', 'guitar_1')

    expect(fetcher).toHaveBeenCalledWith('/separations/abc/tabs/guitar_1')
    expect(result).toEqual(queued)
  })
})
