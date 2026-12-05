# 轻量级 RAG 问答系统

基于 **FastAPI + Milvus + Vue3** 的轻量级 RAG（检索增强生成）问答系统。
大模型与向量模型均使用阿里云百炼（DashScope）：对话 `qwen-plus`，向量 `text-embedding-v3`。

## 功能
- 上传文档（TXT / Markdown / PDF）→ 自动切块 → 向量化 → 存入 Milvus
- 提问 → 检索相关文档片段 → 调用大模型生成回答（流式输出）

## 目录结构
```
backend/     FastAPI 后端（RAG 核心逻辑）
frontend/    Vue3 前端（Vite + axios）
deploy/      Docker 部署（docker-compose / nginx / milvus 官方 compose）
docs/        前端学习路线 + 部署指南
```

## 快速开始

### 1. 后端（开发期）
```bash
cd backend
python -m venv .venv && .venv\Scripts\activate     # Windows
pip install -r requirements.txt
cp .env.example .env        # 填入你的 DASHSCOPE_API_KEY
uvicorn app.main:app --reload
```
打开 http://localhost:8000/docs 即可看到 Swagger 接口文档。

### 2. 前端（开发期）
```bash
cd frontend
npm install
npm run dev
```
打开 Vite 提示的地址（默认 http://localhost:5173）。
开发期 Vite 会把 `/api` 代理到后端 8000 端口，无需关心跨域。

> 前端从零学起？先看 [docs/frontend-learning.md](docs/frontend-learning.md)

### 3. Docker 一键部署
```bash
cd deploy
docker compose up -d --build
```
访问 http://localhost 即可使用整套系统。
详细步骤见 [docs/deploy-guide.md](docs/deploy-guide.md)

## 依赖说明
- 后端不使用 LangChain，手写 RAG 编排，代码少、易读。
- Milvus 用官方 standalone Docker 版（含 etcd + minio）。
