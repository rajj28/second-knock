import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The Python app runs on port 8000. Both the dev server and preview pass API calls through to it.
const proxy = { '/api': 'http://127.0.0.1:8000', '/voice': 'http://127.0.0.1:8000' }

export default defineConfig({
  plugins: [react()],
  // Small files stay files: our security policy blocks fonts written into the CSS as data.
  build: { assetsInlineLimit: 0 },
  server: { proxy },
  preview: { proxy },
})
