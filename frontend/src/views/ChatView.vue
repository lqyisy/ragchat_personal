<script setup>
// 问答页 —— 含 SSE 流式接收，前端最核心的样例
//
// 为什么不用 axios 发这个请求？
//   axios 不支持逐块读取响应体。SSE 是服务器持续推送的小数据块，
//   要用浏览器原生 fetch + ReadableStream 逐块读取并实时渲染。
//   这是前端为数不多"必须用 fetch 而非 axios"的场景，值得记住。
import { ref, nextTick } from 'vue'
import MessageBubble from '../components/MessageBubble.vue'

// 消息列表：user 用户提问，assistant 模型回答
const messages = ref([])
const input = ref('')       // 输入框内容
const loading = ref(false)  // 是否正在生成

// 自动滚动到底部
async function scrollToBottom() {
  await nextTick() // 等 DOM 更新完
  const box = document.querySelector('.messages')
  if (box) box.scrollTop = box.scrollHeight
}

// 发送提问
async function send() {
  const question = input.value.trim()
  if (!question || loading.value) return

  // 推入用户消息和一条空的助手消息（后面流式追加内容）
  messages.value.push({ role: 'user', content: question })
  messages.value.push({ role: 'assistant', content: '', sources: [] })
  input.value = ''
  loading.value = true
  await scrollToBottom()

  try {
    // 用 fetch 发 POST，拿到 response 后用 body.getReader() 逐块读
    // credentials: 'include' —— 携带 httpOnly Cookie（登录态）
    const resp = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question }),
      credentials: 'include',
    })

    if (!resp.ok) throw new Error(`HTTP ${resp.status}`)

    const reader = resp.body.getReader()
    const decoder = new TextDecoder() // 把字节流解码成字符串
    let buffer = ''

    // 循环读取：每次 read() 返回 { value, done }
    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })

      // SSE 数据以 "data: " 开头、"\n\n" 结尾为一条事件
      const parts = buffer.split('\n\n')
      buffer = parts.pop() // 最后一段可能不完整，留在 buffer 下次再处理

      for (const part of parts) {
        const line = part.trim()
        if (!line.startsWith('data: ')) continue
        const payload = line.slice(6) // 去掉 "data: " 前缀
        if (payload === '[DONE]') continue // 结束标记
        try {
          const obj = JSON.parse(payload)
          const last = messages.value[messages.value.length - 1]
          if (obj.sources) {
            // 引用来源事件：回答开始前先到，存到当前助手消息上
            last.sources = obj.sources
          } else if (obj.content) {
            // 回答正文增量片段
            last.content += obj.content
          }
          await scrollToBottom()
        } catch {
          // 解析失败就忽略（可能是格式异常的片段）
        }
      }
    }
  } catch (e) {
    messages.value[messages.value.length - 1].content += `\n\n[请求失败: ${e.message}]`
  } finally {
    loading.value = false
  }
}

// 回车发送（Shift+Enter 换行）
function onKeydown(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    send()
  }
}
</script>

<template>
  <div class="chat-page">
    <div class="messages">
      <div v-if="messages.length === 0" class="welcome">
        向我提问吧 —— 我会根据你上传的文档回答
      </div>
      <MessageBubble
        v-for="(msg, i) in messages"
        :key="i"
        :role="msg.role"
        :content="msg.content"
        :sources="msg.sources"
      />
    </div>

    <div class="input-area">
      <textarea
        v-model="input"
        :disabled="loading"
        placeholder="输入问题，回车发送，Shift+Enter 换行"
        @keydown="onKeydown"
        rows="2"
      />
      <button :disabled="loading || !input.trim()" @click="send">
        {{ loading ? '生成中...' : '发送' }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.chat-page {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 100px);
}
.messages {
  flex: 1;
  overflow-y: auto;
  background: #fff;
  border-radius: 8px;
  padding: 20px;
  margin-bottom: 16px;
}
.welcome {
  color: #86909c;
  text-align: center;
  margin-top: 40px;
  font-size: 15px;
}
.input-area {
  display: flex;
  gap: 12px;
  align-items: flex-end;
}
.input-area textarea {
  flex: 1;
  resize: none;
}
</style>
