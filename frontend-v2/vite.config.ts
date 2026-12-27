import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'

// En desarrollo, API_TARGET indica qué backend usar (por defecto, el local)
const target = process.env.API_TARGET || 'http://localhost:8000'
const proxy = Object.fromEntries(['/api', '/uploads', '/go'].map(p => [p, { target, changeOrigin: true }]))

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      manifest: {
        name: 'PiarApp',
        short_name: 'PiarApp',
        description: 'Tu club de aeromodelismo',
        lang: 'es',
        theme_color: '#33249a',
        background_color: '#33249a',
        display: 'standalone',
        start_url: '/',
        icons: [{ src: '/icon.svg', sizes: 'any', type: 'image/svg+xml', purpose: 'any' }],
      },
      workbox: {
        globPatterns: ['**/*.{js,css,html,svg,woff2}'],
        globIgnores: ['**/hls-*.js'],
        // La API nunca se sirve desde caché: el estado de los canales es información de seguridad
        navigateFallbackDenylist: [/^\/api/, /^\/uploads/, /^\/go/],
      },
    }),
  ],
  server: { host: true, port: 5180, proxy },
  preview: { port: 5181, proxy },
})
