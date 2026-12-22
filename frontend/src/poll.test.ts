import { describe, expect, it, vi } from 'vitest'
import type { Status } from './api'
import { poll } from './poll'

const job = (status: Status) => ({ status })

function setup(...later: Status[]) {
  const controller = new AbortController()
  const refresh = vi.fn(async () => job(later.shift() ?? 'running'))
  const onUpdate = vi.fn()
  const onError = vi.fn()
  const options = { intervalMs: 0, signal: controller.signal, onUpdate, onError }
  return { controller, refresh, onUpdate, onError, options }
}

describe('poll', () => {
  it('asks again until the job is over', async () => {
    const { refresh, onUpdate, options } = setup('running', 'done')

    await poll(async () => job('queued'), refresh, options)

    expect(onUpdate.mock.calls.map(([{ status }]) => status)).toEqual(['queued', 'running', 'done'])
  })

  it.each(['idle', 'done', 'failed'] as const)('does not ask again when it is %s', async (status) => {
    const { refresh, options } = setup()

    await poll(async () => job(status), refresh, options)

    expect(refresh).not.toHaveBeenCalled()
  })

  it('stops when nobody is interested any more', async () => {
    const { controller, refresh, onUpdate, options } = setup()
    onUpdate.mockImplementation(() => controller.abort())

    await poll(async () => job('queued'), refresh, options)

    expect(onUpdate).toHaveBeenCalledOnce()
    expect(refresh).not.toHaveBeenCalled()
  })

  it('ignores an answer that comes too late', async () => {
    const { controller, onUpdate, refresh, options } = setup()

    await poll(
      async () => {
        controller.abort()
        return job('done')
      },
      refresh,
      options,
    )

    expect(onUpdate).not.toHaveBeenCalled()
  })

  it('reports a request that fails', async () => {
    const { onError, options } = setup()

    await poll(
      async () => job('queued'),
      () => Promise.reject(new Error('Request failed: 500')),
      options,
    )

    expect(onError).toHaveBeenCalledExactlyOnceWith('Request failed: 500')
  })

  it('ignores a failure that comes too late', async () => {
    const { controller, refresh, onError, options } = setup()

    await poll(
      () => {
        controller.abort()
        return Promise.reject(new Error('Request failed: 500'))
      },
      refresh,
      options,
    )

    expect(onError).not.toHaveBeenCalled()
  })
})
