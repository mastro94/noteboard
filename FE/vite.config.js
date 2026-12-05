// FE/vite.config.js
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const buildTime = new Date().toISOString()
const commit = process.env.GITHUB_SHA || process.env.COMMIT_SHA || 'local'

export default defineConfig({
  plugins: [react()],
  base: '/',  // servito dal backend FastAPI sulla Pi (stessa origine delle API)
  define: {
    __BUILD_TIME__: JSON.stringify(buildTime),
    __COMMIT_SHA__: JSON.stringify(commit.slice(0,7)),
  },
})
