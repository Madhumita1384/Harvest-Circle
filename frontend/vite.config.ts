import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const API = process.env.VITE_DEV_API ?? 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: true, // listen on 127.0.0.1, localhost and the LAN address (lets you open it on a phone on the same Wi-Fi)
    port: 5173,
    strictPort: true,
    proxy: {
      '/api/ws': { target: API.replace('http', 'ws'), ws: true },
      '/api': API,
      '/uploads': API,
    },
  },
})
