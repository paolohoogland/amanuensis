import type { HttpProxy } from 'vite'

export function passOnCutOffs(proxy: HttpProxy.ProxyServer) {
  proxy.on('proxyRes', (answer, _, response) => {
    answer.on('close', () => {
      if (!answer.complete) {
        response.destroy()
      }
    })
  })
}
