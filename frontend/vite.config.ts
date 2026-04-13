import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import path from 'path'
import { vitePrerenderPlugin } from 'vite-prerender-plugin'

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    vitePrerenderPlugin({
      renderTarget: '#root',
      prerenderScript: path.resolve(__dirname, 'src/prerender.tsx'),
    }),
  ],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  server: {
    port: 5173,
    // Permite que o container receba conexões externas
    host: true,
    proxy: {
      '/api': {
        // Aponta para o container do backend
        target: 'http://backend:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
      '/pb': {
        // Aponta para o container do pocketbase
        target: 'http://pocketbase:8090',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/pb/, ''),
      },
    },
  },
})
