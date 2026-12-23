import { EventEmitter } from 'node:events'
import type { HttpProxy } from 'vite'
import { describe, expect, it, vi } from 'vitest'
import { passOnCutOffs } from './devProxy.ts'

function answerThat(complete: boolean) {
  const proxy = new EventEmitter()
  const answer = Object.assign(new EventEmitter(), { complete })
  const response = { destroy: vi.fn() }
  passOnCutOffs(proxy as unknown as HttpProxy.ProxyServer)
  proxy.emit('proxyRes', answer, {}, response)
  return { answer, response }
}

describe('passOnCutOffs', () => {
  it('cuts off the browser when the backend goes away halfway', () => {
    const { answer, response } = answerThat(false)
    expect(response.destroy).not.toHaveBeenCalled()

    answer.emit('close')

    expect(response.destroy).toHaveBeenCalledOnce()
  })

  it('leaves a complete answer alone', () => {
    const { answer, response } = answerThat(true)

    answer.emit('close')

    expect(response.destroy).not.toHaveBeenCalled()
  })
})
