import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { SeparationApi, Transcription } from '../api'
import { Transcriptions } from './Transcriptions'

function transcription(overrides: Partial<Transcription> = {}): Transcription {
  return { stem: 'guitar_1', status: 'queued', notes: [], error: null, ...overrides }
}

const note = { start: 0, end: 1, pitch: 40, name: 'E2', amplitude: 0.5 }

function fakeApi(...updates: Transcription[]): SeparationApi {
  return {
    upload: vi.fn(),
    get: vi.fn(),
    stemUrl: (id, stem) => `/separations/${id}/stems/${stem}`,
    transcribe: vi.fn().mockResolvedValue(transcription()),
    getTranscription: vi
      .fn()
      .mockImplementation(() => Promise.resolve(updates.shift() ?? transcription())),
    midiUrl: (id, stem) => `/separations/${id}/transcriptions/${stem}/midi`,
  }
}

function renderPanel(api: SeparationApi, stems = ['drums', 'guitar_1', 'bass']) {
  render(<Transcriptions api={api} separationId="abc" stems={stems} pollIntervalMs={0} />)
}

describe('Transcriptions', () => {
  it('offers to transcribe only stems with notes', () => {
    renderPanel(fakeApi())

    expect(screen.getByRole('button', { name: 'Transcribe guitar 1' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Transcribe bass' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Transcribe drums' })).not.toBeInTheDocument()
  })

  it('shows nothing when no stem can be transcribed', () => {
    renderPanel(fakeApi(), ['drums', 'vocals'])

    expect(screen.queryByRole('region', { name: 'Transcriptions' })).not.toBeInTheDocument()
  })

  it('transcribes a stem and offers its midi once done', async () => {
    const api = fakeApi(
      transcription({ status: 'running' }),
      transcription({ status: 'done', notes: [note, note] }),
    )
    renderPanel(api)

    await userEvent.click(screen.getByRole('button', { name: 'Transcribe guitar 1' }))

    const link = await screen.findByRole('link', { name: 'Download guitar 1 MIDI' })
    expect(link).toHaveAttribute('href', '/separations/abc/transcriptions/guitar_1/midi')
    expect(screen.getByText('2 notes')).toBeInTheDocument()
    expect(api.transcribe).toHaveBeenCalledWith('abc', 'guitar_1')
    expect(api.getTranscription).toHaveBeenCalledTimes(2)
  })

  it('shows why a transcription failed', async () => {
    renderPanel(fakeApi(transcription({ status: 'failed', error: 'no notes today' })))

    await userEvent.click(screen.getByRole('button', { name: 'Transcribe bass' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('no notes today')
  })

  it('shows an error when the request fails', async () => {
    const api = fakeApi()
    vi.mocked(api.transcribe).mockRejectedValue(new Error('Request failed: 404'))
    renderPanel(api)

    await userEvent.click(screen.getByRole('button', { name: 'Transcribe bass' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Request failed: 404')
  })
})
