<script setup>
// 消息气泡组件
// props：父组件传进来的只读数据
//   role: 'user' | 'assistant'
//   content: 文本内容
//   sources: 引用来源数组 [{doc_id, source, score}]，仅 assistant 有
defineProps({
  role: { type: String, required: true },
  content: { type: String, default: '' },
  sources: { type: Array, default: () => [] },
})
</script>

<template>
  <div class="bubble" :class="role">
    <div class="avatar">{{ role === 'user' ? '我' : 'AI' }}</div>
    <div class="body">
      <div class="text">
        {{ content || '...' }}
      </div>
      <!-- 引用来源：回答下方列出检索到的文档片段来源 -->
      <div v-if="role === 'assistant' && sources && sources.length" class="sources">
        <div class="sources-title">来源</div>
        <div v-for="(s, i) in sources" :key="s.doc_id + i" class="source-item">
          <span class="idx">[{{ i + 1 }}]</span>
          <span class="src-name">{{ s.source }}</span>
          <span class="src-score">相关度 {{ s.score }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.bubble {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
  align-items: flex-start;
}
.bubble.assistant {
  flex-direction: row;
}
.bubble.user {
  flex-direction: row-reverse;
}
.avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: #3370ff;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  flex-shrink: 0;
}
.bubble.user .avatar {
  background: #00b42a;
}
.body {
  max-width: 70%;
}
.text {
  background: #f7f8fa;
  padding: 10px 14px;
  border-radius: 8px;
  white-space: pre-wrap;
  word-break: break-word;
  font-size: 14px;
}
.bubble.user .text {
  background: #e8f3ff;
}
.sources {
  margin-top: 8px;
  padding: 8px 12px;
  background: #f7f8fa;
  border-radius: 6px;
  font-size: 12px;
}
.sources-title {
  color: #86909c;
  margin-bottom: 4px;
}
.source-item {
  display: flex;
  gap: 8px;
  align-items: center;
  color: #4e5969;
  padding: 2px 0;
}
.idx {
  color: #3370ff;
}
.src-name {
  flex: 1;
}
.src-score {
  color: #86909c;
}
</style>
