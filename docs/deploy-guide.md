# 本地 Docker 部署指南

> 目标：在本机用 Docker 一键跑通整套 RAG 系统（Milvus + 后端 + 前端 + Nginx）。
> 不需要云服务器，本地 Docker Desktop 即可。

---

## 架构总览

```
浏览器 ──http://localhost──▶ nginx (80)
                              ├── /        → 前端静态文件 (Vue 构建产物)
                              └── /api/    → 反代到 backend (8000)
                                                 ├── Milvus (19530)
                                                 │     ├── etcd
                                                 │     └── minio
                                                 └── 百炼 API (外网)
```

四个容器：`milvus`（含 etcd + minio 依赖）、`backend`、`frontend`。
浏览器只和 nginx 通信，**前后端同源，无 CORS 问题**。

---

## 前置准备

1. **安装 Docker Desktop**
   - Windows：https://www.docker.com/products/docker-desktop
   - 安装后启动，确认 `docker --version` 和 `docker compose version` 都能输出

2. **获取百炼 API Key**
   - 登录 https://bailian.console.aliyun.com/
   - 右上角头像 → API-KEY 管理 → 创建，复制 `sk-...` 开头的 Key

---

## 部署步骤

### 1. 配置环境变量
```bash
cd deploy
cp .env.example .env
# 编辑 .env，填入你的 DASHSCOPE_API_KEY
```
`.env` 内容：
```
DASHSCOPE_API_KEY=sk-你的真实Key
```
> docker compose 会自动读取 `deploy/.env`，把变量注入 backend 容器。`.env` 已在 `.gitignore` 中，不会泄露。

### 2. 一键启动
```bash
cd deploy
docker compose up -d --build
```
- `--build`：首次或代码变更后构建镜像
- `-d`：后台运行

首次启动会下载 Milvus / Python / Node / Nginx 镜像，约几分钟，请耐心等待。

### 3. 检查状态
```bash
docker compose ps
```
应看到所有容器状态为 `running`，milvus 的 health 为 `healthy`。
Milvus 启动较慢（依赖 etcd），可能要等 1-2 分钟才变 healthy，backend 会等它就绪后再启动。

### 4. 访问
浏览器打开 http://localhost
- 文档管理页上传一个 TXT/PDF
- 问答页提问，应看到流式回答

---

## 常用运维命令

```bash
# 查看实时日志（排错首选）
docker compose logs -f backend       # 只看后端
docker compose logs -f milvus        # 只看 milvus

# 重启某个服务
docker compose restart backend

# 停止全部（保留数据）
docker compose down

# 停止并删除数据卷（彻底清空 Milvus 数据，慎用！）
docker compose down -v

# 代码改了，重新构建并启动
docker compose up -d --build backend
```

---

## 排错指南

### 1. backend 容器反复重启
最常见原因：Milvus 还没就绪 backend 就启动了。
```bash
docker compose logs milvus    # 看 milvus 是否 healthy
docker compose ps             # 看 milvus 健康状态
```
若 milvus 一直不健康：
- 内存不足：Milvus standalone 至少需要 4GB。Docker Desktop 设置里把内存调到 8GB+。
- 等 2 分钟，etcd 初始化慢。

### 2. 上传文档报 500
```bash
docker compose logs backend | tail -50
```
常见原因：
- `DASHSCOPE_API_KEY` 没填或填错 → 日志会有鉴权错误
- embedding 调用失败 → 检查 Key 是否开通了 `text-embedding-v3` 模型

### 3. 问答无响应 / 一次性吐出全部文字
- 一次性吐出：nginx 缓冲没关。本项目 [nginx.conf](../frontend/nginx.conf) 已设 `proxy_buffering off`，若仍异常检查是否用了自定义配置。
- 无响应：看 Network 面板 `/api/chat` 请求状态，再看 backend 日志。

### 4. 端口冲突
- 80 被占用：改 `docker-compose.yml` 里 `ports: "80:80"` 为 `"8080:80"`，访问 http://localhost:8080
- 8000 / 19530 同理

### 5. 看不到前端页面
```bash
docker compose logs frontend
```
确认 frontend 容器正常。前端是 nginx 托管静态文件，很少出问题。

---

## Docker 知识点（学习重点）

本项目刻意覆盖了这些 Docker 概念，建议对照文件理解：

| 知识点 | 在哪里看 | 要点 |
|---|---|---|
| **Dockerfile 基础** | [backend/Dockerfile](../backend/Dockerfile) | FROM / WORKDIR / COPY / RUN / CMD / EXPOSE |
| **分层缓存** | backend/Dockerfile | 先 COPY requirements.txt 再装依赖，后 COPY 代码——代码变不触发重装依赖 |
| **多阶段构建** | [frontend/Dockerfile](../frontend/Dockerfile) | builder 阶段用 node 构建，最终镜像只有 nginx+静态文件，体积小 |
| **docker compose 编排** | [docker-compose.yml](../deploy/docker-compose.yml) | 多服务、端口映射、环境变量、依赖 |
| **depends_on + healthcheck** | docker-compose.yml | `condition: service_healthy` 让 backend 等 milvus 真正就绪，不只是启动 |
| **环境变量注入** | docker-compose.yml + .env | `${DASHSCOPE_API_KEY}` 从 .env 读取，敏感信息不入镜像 |
| **数据卷持久化** | milvus-standalone/docker-compose.yml | `volumes:` 让 Milvus 数据在 `down` 后仍在，`down -v` 才删 |
| **容器间网络** | nginx.conf | nginx 用服务名 `backend` 访问后端，docker 自动 DNS 解析 |
| **反向代理** | nginx.conf | `proxy_pass` 把 `/api` 转发到后端，实现同源 |

### 为什么 `depends_on` 不够？
`depends_on` 默认只保证"容器启动顺序"，不保证"服务就绪"。Milvus 启动后要等 etcd 初始化、加载集合，这期间 backend 连不上会报错。
本项目用 `condition: service_healthy` + Milvus 的 `healthcheck`，让 backend 等 Milvus 真正健康后再启动——这是生产级做法。

### 为什么多阶段构建？
如果直接把 node 镜像当最终镜像，里面会带着所有 node_modules、源码、构建工具，镜像可能 1GB+。
多阶段构建只把构建产物 `dist/` 拷进 nginx 镜像，最终镜像约 30MB，且不含源码更安全。

---

## 验证部署成功

1. `docker compose ps` 全绿
2. http://localhost 能打开页面
3. 上传一个 TXT → 文档列表出现该文档
4. 提问 → 流式返回答案
5. `docker compose down` 再 `docker compose up -d` → 上传的文档仍在（数据卷持久化生效）
