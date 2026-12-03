import { defineConfig } from 'vite'

export default defineConfig({
  // Caminhos RELATIVOS: o mesmo build funciona em /${{ values.modulo }}/ (cluster) e em / (local)
  base: './',
  server: {
    port: 5173,
    // npm run dev: /api/... vai para a API local (docker compose up ou dotnet run)
    proxy: {
      '/api': 'http://localhost:8080',
    },
  },
})
