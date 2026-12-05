<script setup>
// 根组件：顶部导航 + 路由出口
// router-link 是 Vue Router 提供的导航组件，to 指向路由路径
// router-view 是路由出口，当前路径匹配到的页面会渲染在这里
//
// P0：右侧显示当前用户名 + 登出按钮
import { useRouter } from 'vue-router'
import { authApi } from './api'
import { currentUser, clearCurrentUser } from './router'

const router = useRouter()

async function handleLogout() {
  try {
    await authApi.logout()
  } finally {
    clearCurrentUser()
    router.push('/login')
  }
}
</script>

<template>
  <div class="layout">
    <header class="nav">
      <h1 class="logo">RAG 问答系统</h1>
      <nav v-if="currentUser">
        <router-link to="/">问答</router-link>
        <router-link to="/docs">文档管理</router-link>
      </nav>
      <div class="user-area" v-if="currentUser">
        <span class="username">{{ currentUser.username }}</span>
        <button class="logout-btn" @click="handleLogout">登出</button>
      </div>
    </header>

    <main class="content">
      <router-view />
    </main>
  </div>
</template>

<style scoped>
.layout {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}
.nav {
  display: flex;
  align-items: center;
  gap: 32px;
  padding: 12px 24px;
  background: #fff;
  border-bottom: 1px solid #e5e6eb;
}
.logo {
  font-size: 18px;
  font-weight: 600;
}
.nav nav {
  display: flex;
  gap: 16px;
  flex: 1;
}
.nav nav a {
  text-decoration: none;
  color: #4e5969;
  font-size: 14px;
  padding: 6px 12px;
  border-radius: 6px;
}
.nav nav a.router-link-active {
  color: #3370ff;
  background: #e8f3ff;
}
.user-area {
  display: flex;
  align-items: center;
  gap: 12px;
}
.username {
  font-size: 14px;
  color: #4e5969;
}
.logout-btn {
  padding: 6px 12px;
  border: 1px solid #e5e6eb;
  background: #fff;
  border-radius: 6px;
  font-size: 13px;
  color: #4e5969;
  cursor: pointer;
}
.logout-btn:hover {
  border-color: #3370ff;
  color: #3370ff;
}
.content {
  flex: 1;
  padding: 24px;
  max-width: 1200px;
  width: 100%;
  margin: 0 auto;
}
</style>
