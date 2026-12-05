// axios 封装
// axios 是比浏览器原生 fetch 更好用的 HTTP 库：自动 JSON 转换、拦截器、超时等。
//
// baseURL：所有请求的前缀。
//   开发期 vite 代理 /api → localhost:8000，所以用 '/api'
//   部署期 nginx 同源，也是 '/api'
//   如果某天想直连后端，可在 .env 里设 VITE_API_BASE=http://localhost:8000/api
//
// withCredentials: true —— 携带 httpOnly Cookie（JWT 令牌走 Cookie，非 Authorization 头）。
import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE || '/api',
  timeout: 30000,
  withCredentials: true, // 携带 Cookie：登录态依赖此
})

// 是否正在刷新令牌，避免并发刷新
let isRefreshing = false
// 刷新期间排队等待的请求
let pendingQueue = []

function onRefreshed() {
  pendingQueue.forEach((cb) => cb())
  pendingQueue = []
}

// 响应拦截器：统一处理错误，避免每个调用都写 try/catch
// 401 时静默刷新一次令牌，成功则重放原请求；失败则跳登录页。
api.interceptors.response.use(
  (response) => response.data, // 成功时直接返回 data，调用处就不用写 .data 了
  async (error) => {
    const originalRequest = error.config
    const status = error.response?.status

    // 401 且未重试过 且不是刷新接口本身 → 尝试刷新
    if (status === 401 && !originalRequest._retried && !originalRequest.url.includes('/auth/')) {
      if (isRefreshing) {
        // 已有刷新在进行，排队等
        return new Promise((resolve, reject) => {
          pendingQueue.push(() => {
            originalRequest._retried = true
            api(originalRequest).then(resolve).catch(reject)
          })
        })
      }

      isRefreshing = true
      originalRequest._retried = true
      try {
        await authApi.refresh()
        onRefreshed() // 唤醒排队请求
        return api(originalRequest) // 重放原请求
      } catch (e) {
        pendingQueue = []
        // 刷新失败 → 跳登录
        if (location.pathname !== '/login') location.href = '/login'
        return Promise.reject(new Error('登录已过期，请重新登录'))
      } finally {
        isRefreshing = false
      }
    }

    // 其它错误：打印并抛出可读错误
    const msg = error.response?.data?.detail || error.message || '请求失败'
    console.error('[API 错误]', msg)
    return Promise.reject(new Error(msg))
  }
)

// 认证相关接口
export const authApi = {
  login(username, password) {
    return api.post('/auth/login', { username, password })
  },
  refresh() {
    return api.post('/auth/refresh')
  },
  logout() {
    return api.post('/auth/logout')
  },
  me() {
    return api.get('/auth/me')
  },
}

// 文档相关接口
export const docsApi = {
  // 上传文件：用 FormData 包装文件对象，Content-Type 由 axios 自动设为 multipart
  upload(file) {
    const form = new FormData()
    form.append('file', file)
    return api.post('/documents/upload', form)
  },
  // 文档列表
  list() {
    return api.get('/documents')
  },
  // 删除文档
  remove(docId) {
    return api.delete(`/documents/${docId}`)
  },
}

export default api
