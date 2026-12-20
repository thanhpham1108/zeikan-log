import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const testApiPort = process.env.ZEIKAN_E2E_API_PORT
const apiPort = testApiPort ? Number(testApiPort) : 8021

export default defineConfig({
  plugins: [vue()],
  cacheDir: testApiPort ? 'node_modules/.vite-test' : undefined,
  build: { target: 'es2022', sourcemap: false, assetsInlineLimit: 0 },
  server: {
    host: '127.0.0.1',
    fs: { strict: true, allow: [import.meta.dirname] },
    proxy: { '/api/v1/': { target: 'http://127.0.0.1:' + apiPort, changeOrigin: true } },
  },
})
