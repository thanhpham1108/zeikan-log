import { defineConfig } from '@playwright/test'
import { existsSync } from 'node:fs'
export default defineConfig({
  testDir: './tests',
  timeout: 90000,
  expect: { timeout: 18000 },
  workers: 1,
  reporter: 'list',
  use: {
    baseURL: process.env.ZEIKAN_E2E_URL,
    channel: existsSync('/Applications/Google Chrome.app') ? 'chrome' : undefined,
    viewport: { width: 1376, height: 896 },
    trace: 'off',
    screenshot: 'off',
    video: 'off',
  },
})
