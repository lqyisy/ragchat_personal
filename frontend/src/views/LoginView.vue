<script setup>
// 登录页 —— P0 新增
// 提交账号密码 → 后端 Set-Cookie 写入 httpOnly 的 access/refresh token → 跳首页
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { authApi } from '../api'
import { fetchCurrentUser } from '../router'

const router = useRouter()
const route = useRoute()
const username = ref('')
const password = ref('')
const loading = ref(false)
const errorMsg = ref('')

async function handleLogin() {
  if (!username.value || !password.value || loading.value) return
  loading.value = true
  errorMsg.value = ''
  try {
    await authApi.login(username.value, password.value)
    await fetchCurrentUser()
    router.push(route.query.redirect || '/')
  } catch (e) {
    errorMsg.value = e.message
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <form class="login-card" @submit.prevent="handleLogin">
      <h2>RAG 问答系统</h2>
      <p class="hint">请登录后使用</p>

      <label>
        <span>用户名</span>
        <input v-model="username" type="text" autocomplete="username" :disabled="loading" />
      </label>

      <label>
        <span>密码</span>
        <input v-model="password" type="password" autocomplete="current-password" :disabled="loading" />
      </label>

      <p v-if="errorMsg" class="error">{{ errorMsg }}</p>

      <button type="submit" :disabled="loading || !username || !password">
        {{ loading ? '登录中...' : '登录' }}
      </button>
    </form>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #f7f8fa;
}
.login-card {
  width: 320px;
  background: #fff;
  border-radius: 12px;
  padding: 32px 28px;
  display: flex;
  flex-direction: column;
  gap: 16px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
}
.login-card h2 {
  margin: 0;
  font-size: 20px;
}
.hint {
  color: #86909c;
  font-size: 13px;
  margin: -8px 0 8px;
}
label {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 13px;
  color: #4e5969;
}
input {
  padding: 8px 12px;
  border: 1px solid #e5e6eb;
  border-radius: 6px;
  font-size: 14px;
  outline: none;
}
input:focus {
  border-color: #3370ff;
}
.error {
  color: #f53f3f;
  font-size: 13px;
  margin: 0;
}
button {
  margin-top: 8px;
  padding: 10px;
  background: #3370ff;
  color: #fff;
  border: none;
  border-radius: 6px;
  font-size: 14px;
  cursor: pointer;
}
button:disabled {
  background: #a9c8ff;
  cursor: not-allowed;
}
</style>
