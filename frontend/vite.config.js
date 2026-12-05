import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// Vite 配置
// 开发期：把所有 /api 开头的请求代理到后端 8000 端口，
//         这样浏览器看到的是同源请求，不会触发 CORS。
// 部署期：前端构建成静态文件，由 nginx 托管，nginx 再反代 /api 到后端，
//         同样是同源，所以这套配置只在 dev 时生效。
export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})
