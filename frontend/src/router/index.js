// 路由配置
// createWebHistory 创建 HTML5 history 模式路由（URL 不带 #）
// routes 数组：路径 → 组件 的映射
import { createWebHistory, createRouter } from 'vue-router'
import { ref } from 'vue'
import ChatView from '../views/ChatView.vue'
import DocsView from '../views/DocsView.vue'
import LoginView from '../views/LoginView.vue'
import { authApi } from '../api'

// 当前登录用户（模块级单例，P4 再迁 Pinia）
export const currentUser = ref(null)

const routes = [
  { path: '/login', name: 'login', component: LoginView, meta: { public: true } },
  { path: '/', name: 'chat', component: ChatView },
  { path: '/docs', name: 'docs', component: DocsView },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// 全局守卫：未登录访问受保护页 → 跳 /login
// 用 currentUser 是否已加载判断，避免每次切路由都打 /me
router.beforeEach(async (to) => {
  if (to.meta.public) return true

  if (!currentUser.value) {
    try {
      currentUser.value = await authApi.me()
    } catch {
      return { name: 'login', query: { redirect: to.fullPath } }
    }
  }
  return true
})

// 登录后填充 currentUser（LoginView 调用）
export async function fetchCurrentUser() {
  currentUser.value = await authApi.me()
  return currentUser.value
}

// 登出后清空
export function clearCurrentUser() {
  currentUser.value = null
}

export default router
