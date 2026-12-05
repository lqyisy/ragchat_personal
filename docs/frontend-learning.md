# 前端学习路线（从 JS 到 Vue3 联调）

> 目标：不是成为前端工程师，而是**能看懂本项目前端代码、能做前后端联调、能用 F12 定位问题**。
> 学习量刻意压到最小，只学联调必需的部分。

---

## 阶段 1：JavaScript 够用即可（1-2 天）

### 必须掌握
```js
// 1. 变量：用 const / let，不用 var
const name = 'rag'      // 不可重新赋值
let count = 0           // 可重新赋值

// 2. 箭头函数：相当于 Python 的 lambda，但更常用
const add = (a, b) => a + b
const greet = (name) => { return `你好，${name}` }

// 3. 数组方法：map / filter（后端同学类比 Python 列表推导）
const nums = [1, 2, 3]
nums.map(n => n * 2)        // [2, 4, 6]   —— 对每个元素变换
nums.filter(n => n > 1)     // [2, 3]      —— 过滤

// 4. 对象解构：取对象字段
const user = { name: 'tom', age: 20 }
const { name, age } = user  // name='tom', age=20

// 5. async/await：异步调用，类比 Python 的 asyncio
async function getData() {
  const resp = await fetch('/api/documents')  // 等响应回来
  const data = await resp.json()              // 等解析完成
  console.log(data)
}
```

### 发请求：axios vs fetch
```js
// axios（本项目用）：更简单，自动转 JSON
import axios from 'axios'
const data = await axios.get('/api/documents')  // data 就是响应体

// fetch（浏览器原生）：流式场景必须用它
const resp = await fetch('/api/chat', { method: 'POST', body: '...' })
```

**记住一句话**：普通接口用 axios，流式接口用 fetch。本项目 [api/index.js](../frontend/src/api/index.js) 是 axios 样例，[ChatView.vue](../frontend/src/views/ChatView.vue) 是 fetch 流式样例。

---

## 阶段 2：Vue3 核心（2-3 天）

看本项目代码时，重点理解这几个概念：

### 响应式：ref
```js
import { ref } from 'vue'
const count = ref(0)       // 包一层 ref
count.value++              // JS 里用 .value 取值/赋值
// 模板里直接用 count，不用 .value，值变了页面自动更新
```
对应本项目：`const documents = ref([])` —— 列表数据变了，表格自动刷新。

### 模板语法
```html
<template>
  <!-- 条件渲染 -->
  <p v-if="errorMsg">{{ errorMsg }}</p>

  <!-- 循环渲染，:key 必须唯一 -->
  <li v-for="doc in documents" :key="doc.doc_id">{{ doc.source }}</li>

  <!-- 双向绑定：输入框内容同步到 input 变量 -->
  <input v-model="input" />

  <!-- 事件绑定：@click / @keydown -->
  <button @click="send">发送</button>
</template>
```

### 组件结构（`<script setup>` 单文件组件）
```vue
<script setup>
// 这里写 JS：导入、定义变量、函数
import { ref, onMounted } from 'vue'
const msg = ref('hello')
onMounted(() => { console.log('页面加载完') })
</script>

<template>
  <!-- 这里写 HTML -->
  <div>{{ msg }}</div>
</template>

<style scoped>
/* 这里写 CSS，scoped 表示只作用于当前组件 */
</style>
```
**这三块就是一个 Vue 组件的全部**。看懂这个结构，就能看懂本项目所有 `.vue` 文件。

### 组件通信：props
父组件传数据给子组件：
```vue
<!-- 父组件 -->
<MessageBubble role="user" content="你好" />

<!-- 子组件 MessageBubble.vue -->
<script setup>
defineProps({
  role: String,
  content: String
})
</script>
```
对应本项目：[MessageBubble.vue](../frontend/src/components/MessageBubble.vue)。

### 生命周期：onMounted
```js
onMounted(() => {
  // 页面渲染完触发，通常在这里调接口拿初始数据
  loadDocs()
})
```

---

## 阶段 3：工程化（1-2 天）

### Vite 项目结构
```
frontend/
├── index.html          # 入口 HTML
├── vite.config.js      # Vite 配置（代理在这里）
├── package.json        # 依赖清单
└── src/
    ├── main.js         # 应用入口
    ├── App.vue         # 根组件
    ├── router/         # 路由配置
    ├── api/            # axios 封装
    ├── views/          # 页面组件
    └── components/     # 通用组件
```

### 路由（vue-router）
```js
const routes = [
  { path: '/', component: ChatView },
  { path: '/docs', component: DocsView },
]
```
浏览器访问 `/docs` 就渲染 DocsView。对应本项目 [router/index.js](../frontend/src/router/index.js)。

### 环境变量
- Vite 中只有 `VITE_` 开头的变量会暴露给前端
- 见 [frontend/.env.example](../frontend/.env.example)

---

## 阶段 4：联调实战（核心，边做边学）

### 最重要的技能：F12 Network 面板

按 F12 打开开发者工具 → Network 标签。这是你定位前后端问题的第一工具。

**看什么：**
1. **请求是否发出** —— 没看到请求 = 前端代码没执行到 / URL 写错
2. **请求 URL 和 Method** —— 确认路径、方法对不对
3. **状态码**：
   - `200` 成功
   - `422` 请求参数不对（FastAPI 校验失败，看 Response 里的 detail）
   - `500` 后端报错（去看后端控制台日志）
   - `404` 路径不对
   - `(CORS error)` 跨域被拦 —— 检查 vite 代理或后端 CORS
4. **Response** —— 后端实际返回的内容
5. **Payload / Headers** —— 发出去的参数和头

### 联调流程（本项目）
1. 启动后端：`cd backend && uvicorn app.main:app --reload`（端口 8000）
2. 启动前端：`cd frontend && npm run dev`（端口 5173）
3. 打开 http://localhost:5173
4. 操作页面，F12 看 Network：
   - 上传文档 → 应看到 `POST /api/documents/upload`，状态 200
   - 提问 → 应看到 `POST /api/chat`，类型为 `eventsource`，响应逐块到达

### 常见坑

**Q：前端报 CORS 错误？**
A：开发期检查 [vite.config.js](../frontend/vite.config.js) 的 proxy 配置；部署期检查 nginx 的 `/api` 反代。本项目设计上前后端同源，正常不会有 CORS。

**Q：Network 里请求是红色的？**
A：点开看 Status。422 看后端 schema 校验提示，500 看后端日志，failed 看是不是后端没启动。

**Q：流式回答不出来，一次性全吐？**
A：nginx 缓冲没关。本项目 [nginx.conf](../frontend/nginx.conf) 已设 `proxy_buffering off`。

**Q：改了前端代码页面没变？**
A：Vite 一般会热更新；偶尔失灵就 Ctrl+C 重启 `npm run dev`。

---

## 推荐学习资源
- 现代 JavaScript 教程：https://zh.javascript.info （挑前几章看）
- Vue3 官方文档：https://cn.vuejs.org/guide/ （重点看"基础"和"深入组件"前几节）
- 不建议一开始就看全套教程，**带着本项目代码对照看**最快
