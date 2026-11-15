import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    // 端口被占用时明确报错，避免换端口后与后端跨域白名单不一致。
    strictPort: true,
  },
})
