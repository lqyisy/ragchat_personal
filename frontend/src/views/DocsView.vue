<script setup>
// 文档管理页 —— 前端入门样例
// 这个页面展示了最典型的前端数据流：
//   1. onMounted 时调接口拿列表（ref 存数据）
//   2. v-for 把列表渲染出来
//   3. 用户操作（上传/删除）调接口 → 成功后刷新列表
// 看懂这一页，就懂了大半个 Vue。
import { ref, onMounted } from 'vue'
import { docsApi } from '../api'

// ref() 创建响应式数据：值变了，页面自动更新
const documents = ref([])        // 文档列表
const uploading = ref(false)     // 上传中状态
const errorMsg = ref('')         // 错误信息

// 获取文档列表
async function loadDocs() {
  try {
    documents.value = await docsApi.list()
  } catch (e) {
    errorMsg.value = e.message
  }
}

// 页面加载完成时调用（相当于 React 的 useEffect([])）
onMounted(loadDocs)

// 上传文件
// <input type="file" @change> 触发，event.target.files 是选中的文件列表
async function handleUpload(event) {
  const file = event.target.files?.[0]
  if (!file) return
  uploading.value = true
  errorMsg.value = ''
  try {
    await docsApi.upload(file)
    await loadDocs() // 刷新列表
  } catch (e) {
    errorMsg.value = e.message
  } finally {
    uploading.value = false
    // 清空 input，这样选同一个文件还能再次触发 change
    event.target.value = ''
  }
}

// 删除文档
async function handleDelete(docId) {
  if (!confirm('确认删除该文档？')) return
  try {
    await docsApi.remove(docId)
    await loadDocs()
  } catch (e) {
    errorMsg.value = e.message
  }
}
</script>

<template>
  <div class="docs-page">
    <h2>文档管理</h2>
    <p class="hint">支持 TXT / Markdown / PDF。上传后会自动切块、向量化并入库。</p>

    <!-- 文件上传 -->
    <div class="upload-row">
      <label class="upload-btn">
        <input type="file" accept=".txt,.md,.markdown,.pdf" @change="handleUpload" />
        <span>{{ uploading ? '上传中...' : '选择文件上传' }}</span>
      </label>
    </div>

    <p v-if="errorMsg" class="error">{{ errorMsg }}</p>

    <!-- 文档列表 -->
    <table class="doc-table">
      <thead>
        <tr>
          <th>文件名</th>
          <th>分块数</th>
          <th>文档 ID</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <!-- v-if：列表为空时显示占位 -->
        <tr v-if="documents.length === 0">
          <td colspan="4" class="empty">还没有文档，先上传一个试试</td>
        </tr>
        <!-- v-for：循环渲染每一行，:key 给每项唯一标识 -->
        <tr v-for="doc in documents" :key="doc.doc_id">
          <td>{{ doc.source }}</td>
          <td>{{ doc.chunks }}</td>
          <td class="mono">{{ doc.doc_id }}</td>
          <td>
            <button class="secondary" @click="handleDelete(doc.doc_id)">删除</button>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.docs-page h2 {
  margin-bottom: 8px;
}
.hint {
  color: #86909c;
  font-size: 13px;
  margin-bottom: 20px;
}
.upload-row {
  margin-bottom: 20px;
}
.upload-btn {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  background: #3370ff;
  color: #fff;
  padding: 8px 16px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 14px;
}
.upload-btn input {
  display: none;
}
.error {
  color: #f53f3f;
  margin-bottom: 12px;
}
.doc-table {
  width: 100%;
  background: #fff;
  border-radius: 8px;
  overflow: hidden;
  border-collapse: collapse;
}
.doc-table th,
.doc-table td {
  padding: 12px 16px;
  text-align: left;
  border-bottom: 1px solid #f0f2f5;
  font-size: 14px;
}
.doc-table th {
  background: #f7f8fa;
  color: #4e5969;
  font-weight: 500;
}
.empty {
  text-align: center;
  color: #86909c;
  padding: 32px;
}
.mono {
  font-family: monospace;
  color: #86909c;
  font-size: 12px;
}
</style>
