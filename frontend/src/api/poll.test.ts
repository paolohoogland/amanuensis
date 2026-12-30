import { afterEach, describe, expect, it, vi } from 'vitest'
import { ConnectionError, type Status } from './client'
import { poll } from './poll'

const job = (status: Status) => ({ status })

function setup(...later: Status[]) {
  const controller = new AbortController()
  const refresh = vi.fn(async () => job(later.shift() ?? 'running'))
  const onUpdate = vi.fn()
  const onLost = vi.fn()
  const onError = vi.fn()
  const options = { intervalMs: 0, signal: controller.signal, onUpdate, onLost, onError }
  return { controller, refresh, onUpdate, onLost, onError, options }
}

describe('poll', () => {
  afterEach(() => vi.useRealTimers())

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
    const { onLost, onError, options } = setup()

    await poll(
      async () => job('queued'),
      () => Promise.reject(new Error('Request failed: 500')),
      options,
    )

    expect(onError).toHaveBeenCalledExactlyOnceWith('Request failed: 500')
    expect(onLost).not.toHaveBeenCalled()
  })

  it('goes on after the connection is lost', async () => {
    const { refresh, onUpdate, onLost, onError, options } = setup('running', 'done')
    refresh.mockRejectedValueOnce(new ConnectionError())

    await poll(async () => job('queued'), refresh, options)

    expect(onUpdate.mock.calls.map(([{ status }]) => status)).toEqual(['queued', 'running', 'done'])
    expect(onLost).toHaveBeenCalledOnce()
    expect(onError).not.toHaveBeenCalled()
  })

  it('repeats the first request until it gets through', async () => {
    const { refresh, onUpdate, options } = setup()
    const request = vi
      .fn(async () => job('done'))
      .mockRejectedValueOnce(new ConnectionError())
      .mockRejectedValueOnce(new ConnectionError())

    await poll(request, refresh, options)

    expect(request).toHaveBeenCalledTimes(3)
    expect(refresh).not.toHaveBeenCalled()
    expect(onUpdate).toHaveBeenCalledExactlyOnceWith(job('done'))
  })

  it('waits longer after each failure, up to ten seconds, until it gets through', async () => {
    vi.useFakeTimers()
    const start = Date.now()
    const times: number[] = []
    const { options } = setup()
    const refresh = async () => {
      times.push((Date.now() - start) / 1000)
      if (times.length <= 5) {
        throw new ConnectionError()
      }
      return job(times.length === 6 ? 'running' : 'done')
    }

    const polling = poll(async () => job('queued'), refresh, { ...options, intervalMs: 1000 })
    await vi.runAllTimersAsync()
    await polling

    expect(times).toEqual([1, 3, 7, 15, 25, 35, 36])
  })

  it('stops trying when nobody is interested any more', async () => {
    const { controller, onLost, onError, options } = setup()
    const refresh = vi.fn(() => Promise.reject(new ConnectionError()))
    onLost.mockImplementation(() => controller.abort())

    await poll(async () => job('queued'), refresh, options)

    expect(refresh).toHaveBeenCalledOnce()
    expect(onError).not.toHaveBeenCalled()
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
