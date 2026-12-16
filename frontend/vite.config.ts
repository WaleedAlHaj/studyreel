import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [react()],
  // The online demo is served from /studyreel/ on GitHub Pages.
  base: process.env.VITE_BASE ?? '/',
  server: {
    // During development, API calls go to the FastAPI backend.
    proxy: { '/api': 'http://localhost:8000' },
  },
});
