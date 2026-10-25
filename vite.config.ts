import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { authPlugin } from './src/server/authPlugin.ts'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), authPlugin()],
  server: {
    proxy: {
      '/api/analyze': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/api/analyze-multi': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/api/health': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/api/ready': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/api/model-info': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/api/classes': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})

