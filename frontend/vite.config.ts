import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Builds straight into app/static so bot.py's existing FileResponse/StaticFiles
// mount picks it up with no backend changes. Base must match the /static mount.
export default defineConfig({
  plugins: [react()],
  base: '/static/',
  build: {
    outDir: '../app/static',
    emptyOutDir: true,
  },
  server: {
    proxy: {
      '/api': 'http://localhost:7860',
    },
  },
})
