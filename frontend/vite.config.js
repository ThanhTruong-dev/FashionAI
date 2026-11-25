import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {
    chunkSizeWarningLimit: 700,
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [
            { name: 'vendor-three', test: /node_modules[\\/]three/ },
            { name: 'vendor-react', test: /node_modules[\\/](react|react-dom|react-router|axios)/ },
          ],
        },
      },
    },
  },
  server: {
    host: true, // Cho phép kết nối từ bên ngoài container Docker
    port: 3000,
    strictPort: true,
    watch: {
      usePolling: true, // Giúp Docker nhận diện thay đổi file khi code
    },
  },
});
