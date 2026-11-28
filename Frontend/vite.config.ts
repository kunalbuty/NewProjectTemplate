import { defineConfig, loadEnv } from 'vite'
import { fileURLToPath } from 'node:url'
import react from '@vitejs/plugin-react'

export default defineConfig(({ mode }) => {
  const config = loadEnv(
    mode,
    fileURLToPath(new URL('..', import.meta.url)),
    '',
  )
  return {
    plugins: [react()],
    envDir: '..',
    server: {
      port: Number(config.FRONTEND_PORT || 5173),
      strictPort: true,
      proxy: { '/api': `http://127.0.0.1:${config.BACKEND_PORT || 8000}` },
    },
  }
})
