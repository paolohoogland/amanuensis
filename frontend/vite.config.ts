import { alphaTab } from '@coderline/alphatab-vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'
import { passOnCutOffs } from './devProxy.ts'

export default defineConfig({
  plugins: [react(), alphaTab()],
  server: {
    proxy: {
      '/separations': { target: 'http://localhost:8000', configure: passOnCutOffs },
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
  },
})
