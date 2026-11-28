import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { authPlugin } from './src/server/authPlugin.ts'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), authPlugin()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    allowedHosts: true, // Allow HTTPS tunnels (Cloudflare, ngrok, localtunnel)
    cors: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        secure: false,
      },
      '/docs': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/openapi.json': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})

