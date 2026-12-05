# RAG_CHAT_SYSTEM 工程化升级规格说明 (Spec)

> 版本: v1.0
> 日期: 2026-08-19
> 状态: 待确认

本文档将项目从 demo 级升级到接近企业级的完整路线,分为 6 个阶段(P0–P4 + 长期)。每个阶段包含:背景、目标、具体任务、涉及文件、验收标准、风险。确认后按阶段逐步实施,每阶段独立可交付。

---

## 0. 项目现状基线

| 维度 | 现状 |
|---|---|
| 后端 | FastAPI 0.115 + DashScope(qwen-plus / text-embedding-v3) + Milvus 2.5 (IVF_FLAT/COSINE) |
| 前端 | Vue3 + Vite,两个视图(Chat / Docs),原生 fetch SSE |
| 认证 | **无** |
| 测试 | **无** |
| 日志/指标 | 仅 `print()`,无结构化日志、无 request_id、无指标 |
| 元数据 | 无关系型库,文档列表从 Milvus 反查 dedup,limit 16384 |
| RAG | 纯密集 ANN,top_k=4,无阈值/无重排/无混合检索/无引用 |
| 并发 | DashScope 同步调用包在 async 端点里,阻塞事件循环 |
| CI/CD | 无,仓库非 git 仓库 |
| 安全 | API Key 硬编码泄漏于 `.env` 与 `test.py`,无限流,文件全量入内存 |

关键文件:
- [backend/app/main.py](../backend/app/main.py)
- [backend/app/config.py](../backend/app/config.py)
- [backend/app/services/rag.py](../backend/app/services/rag.py)
- [backend/app/services/llm.py](../backend/app/services/llm.py)
- [backend/app/services/embedding.py](../backend/app/services/embedding.py)
- [backend/app/services/milvus_store.py](../backend/app/services/milvus_store.py)
- [backend/app/routers/chat.py](../backend/app/routers/chat.py)
- [backend/app/routers/documents.py](../backend/app/routers/documents.py)
- [backend/app/utils/text_split.py](../backend/app/utils/text_split.py)
- [deploy/docker-compose.yml](../deploy/docker-compose.yml)
- [frontend/src/views/ChatView.vue](../frontend/src/views/ChatView.vue)

---

## P0 — 安全止血(立即)

### 背景
API Key 真实泄漏;无任何鉴权;上传接口可被大文件打满内存。这是上线前的硬性阻塞项。

### 目标
消除已泄漏凭据、建立基础访问控制、堵住 DoS 入口。

### 任务
1. **撤换泄漏的 DashScope Key**
   - 在阿里云控制台吊销 `sk-273a6ec3...` 并重新生成。
   - 删除 [test.py](../test.py) 中硬编码 key(或移除该无关文件)。
   - Key 仅通过环境变量注入,不落盘仓库;确认 `.gitignore` 覆盖 `backend/.env`、`deploy/.env`。
2. **认证鉴权(JWT + Refresh Token)**
   - 新增 `app/core/security.py`(JWT 签发/校验)+ `app/routers/auth.py`(登录、刷新 token)。
   - Access Token 短命(15 分钟)、Refresh Token 长命(7 天),前端静默刷新。
   - 所有 `/api` 路由加 `Depends(get_current_user)`;文档操作做所有权校验(上传者才能删除)。
   - 用户表与凭据存入 PostgreSQL(P3 元数据库的前置最小表)。
3. **上传加固**
   - [documents.py](../backend/app/routers/documents.py) `POST /upload`:改为流式读取 + 大小上限(默认 20MB,可配置)。
   - 按 content-type / magic number 校验真实文件类型,不只看扩展名。
4. **Milvus 表达式注入修复**
   - [milvus_store.py](../backend/app/services/milvus_store.py) `delete_doc`:对 `doc_id` 做 16 位 hex 格式校验后再拼表达式。
5. **限流**
   - 接入 `slowapi`,chat/upload 接口按用户/IP 限流(如 20 次/分钟)。
6. **CORS / 基础设施收敛**
   - CORS `allow_methods/headers` 收敛到实际所需;Minio 控制台端口(9001)不对外映射。

### 验收标准
- [ ] 旧 Key 已吊销,仓库内 grep 不到明文 key。
- [ ] 未携带 token 访问任意 `/api` 接口返回 401。
- [ ] 上传超过阈值的文件返回 413。
- [ ] 超过限流阈值返回 429。
- [ ] 非法 `doc_id` 格式被 400 拒绝。

### 风险
- 引入认证会破坏现有无 token 的前端调用,需同步改造前端(见 P4)。

---

## P1 — 工程化底座(可观测性 + 异步化 + 测试骨架)

### 背景
无日志、无指标、同步阻塞、零测试,无法在生产定位问题也无法保证质量。

### 目标
建立结构化日志与指标、解除事件循环阻塞、搭建可运行的测试框架。

### 任务
1. **结构化日志 + request_id**
   - 新增 `app/core/logging.py`,JSON 格式日志。
   - 中间件为每个请求生成 `request_id`,注入日志上下文与响应头 `X-Request-ID`。
   - chat 错误不再把堆栈流给用户,仅返回通用提示,堆栈入日志。
2. **异步化**
   - [embedding.py](../backend/app/services/embedding.py) / [llm.py](../backend/app/services/llm.py):改用 DashScope 异步接口,或 `await run_in_threadpool(...)`。
   - `dashscope.api_key` 改为启动时设一次(per-call 传参),消除每调用设全局的竞态。
3. **Milvus 连接健壮性**
   - [milvus_store.py](../backend/app/services/milvus_store.py):移除裸 `_connected` 全局,加连接池/重连逻辑;lifespan 关闭时断开连接。
4. **重试与降级**
   - DashScope 调用加指数退避重试(tenacity);LLM 失败降级返回提示。
5. **测试骨架**
   - 新增 `backend/tests/` + `pytest` + `pytest-asyncio` + `httpx`(TestClient)。
   - 单元:`text_split`、`build_context`、embedding batch 逻辑。
   - 集成:上传→检索→回答(mock DashScope)。
   - 覆盖率门槛(configure `pytest-cov`)。
6. **指标(可选先行)**
   - Prometheus `/metrics`:请求数、延迟分位、检索命中数、LLM token 消耗。

### 验收标准
- [ ] 每条日志带 `request_id`,响应头可查。
- [ ] chat 异常不再泄漏堆栈给前端。
- [ ] 并发压测下事件循环不再被 DashScope 同步调用阻塞(吞吐显著提升)。
- [ ] `pytest` 全绿,覆盖率 ≥ 阈值。
- [ ] Milvus 重启后无需重启后端即可自动重连。

### 风险
- 异步化可能改变 `answer_stream` 生成器结构,需重新验证 SSE 流式输出。

---

## P2 — RAG 检索质量(核心竞争力)

### 背景
当前 [rag.py](../backend/app/services/rag.py) 为最朴素密集检索,无关 chunk 直接喂给 LLM,无溯源。这是 demo 与企业级 RAG 的核心差距。

### 目标
显著提升回答准确率与可信度,支持来源引用。

### 任务
1. **分数阈值过滤**
   - `retrieve` 丢弃 cosine 分数低于阈值的 chunk(阈值可配置)。
2. **Rerank 重排(云端 API)**
   - 召回 top 20 → 调用云端 rerank API(如 DashScope rerank 服务)重排取 top_k。
   - 新增 `app/services/reranker.py`,封装云端调用 + 重试 + 缓存。
3. **混合检索(Elasticsearch + ik 分词)**
   - 新增 ES 服务(部署于 docker-compose),ik 中文分词器。
   - 文档入库时同步写 ES(文本)与 Milvus(向量)。
   - 检索时 ES BM25 + Milvus 密集向量,RRF 融合排序。
4. **Query 改写**
   - 多查询展开 / 子问题分解 / HyDE,提升召回。
5. **引用溯源**
   - `answer_stream` 返回结构化事件:除 `content` 外,增加 `sources: [{doc_id, source, score, snippet}]`。
   - 前端展示来源卡片。

### 验收标准
- [ ] 低相关 chunk 不再进入 LLM 上下文。
- [ ] 引入 rerank 后,人工评测集准确率提升。
- [ ] 前端能展示每条回答的来源文档与片段。
- [ ] 混合检索召回率高于纯密集基线。

### 风险
- Rerank 模型增加延迟与成本(可加缓存/异步预排)。
- 混合检索引入新组件,部署复杂度上升。

---

## P3 — 数据与业务可扩展(元数据库 + 会话 + 多租户)

### 背景
文档元数据从 Milvus 反查不可扩展;无会话历史;单集合无租户隔离。

### 目标
引入关系型元数据库、支持多轮对话、支持多租户隔离。

### 任务
1. **关系型元数据库**
   - 引入 PostgreSQL + SQLAlchemy/SQLModel。
   - 新增 `app/db/`、`app/models/`(ORM 文档元数据:上传时间、owner、size、status、tags、chunk 数)。
   - `list_docs` / `delete_doc` 走元数据库;`delete_doc` 返回真实删除数,并同步删 Milvus 向量。
2. **会话历史**
   - 持久化对话(按 session/user),支持多轮上下文注入。
   - 新增 `app/routers/sessions.py` / `app/models/conversation.py`。
3. **多租户隔离**
   - Milvus 按 `tenant_id` 分区(partition),元数据库所有表带 `tenant_id`,查询过滤。
4. **分页**
   - `list_docs` 改为游标/offset 分页,移除 16384 硬上限。

### 验收标准
- [ ] 文档列表来自元数据库,支持分页。
- [ ] `delete_doc` 同步清理 Milvus 向量,返回真实计数。
- [ ] 支持多轮对话,后端按 session 拼接上下文。
- [ ] 不同租户数据互相不可见。

### 风险
- 引入 Postgres 增加部署组件;需迁移脚本与数据回填。

---

## P4 — 长期维护(CI/CD + 前端工程化 + API 版本化)

### 背景
非 git 仓库、无 CI、前端无类型/无 lint/无 Markdown 渲染,长期不可维护。

### 目标
建立可持续交付与高质量前端工程。

### 任务
1. **仓库与 CI/CD**
   - `git init`;清理 `.venv`、`chat_body.json`、`test_doc.txt`、`sadvdg.jpg`、`test.py` 等无关文件。
   - **最小 CI 尽早起步**(P0/P1 即配置):GitHub Actions 跑 `ruff lint` + `pytest`,PR 必须通过。
   - **CD(镜像推送/自动部署)延后**:P3/P4 再加,与 CI 分开引入。
2. **依赖与配置**
   - `requirements.txt` → `pyproject.toml` + lock;修正 [config.py](../backend/app/config.py) 默认模型与 `.env` 漂移。
   - dev/staging/prod 环境分离;`.env` 路径绝对化。
3. **API 版本化**
   - 路由前缀 `/api/v1`;完善 OpenAPI 错误响应 schema。
4. **后端多 worker**
   - gunicorn + uvicorn workers;SSE/共享状态用 Redis。
5. **前端工程化**
   - TypeScript 迁移、Pinia 状态管理、ESLint/Prettier。
   - Markdown 渲染(markdown-it + 代码高亮)。
   - 来源引用展示、流式中断/重试、错误态 UI。
   - Vitest + Vue Test Utils 前端测试。

### 验收标准
- [ ] PR 必须通过 CI lint + test 才能合并。
- [ ] 前端正确渲染 Markdown 与代码块。
- [ ] 前端展示来源、支持中断/重试。
- [ ] `/api/v1` 前缀生效,旧路径废弃通告。

### 风险
- TS 迁移工作量大,可渐进式(`.vue` 逐文件)。

---

## 推进顺序与依赖

```
P0(安全) ──► P1(底座) ──► P2(RAG质量) ──► P3(数据/业务) ──► P4(长期维护)
                ▲                                            │
                └──────── 前端随各阶段同步改造 ◄──────────────┘
```

- P0 与 P1 有弱依赖(认证依赖日志中间件)。
- P2 可与 P3 部分并行。
- P4 的前端 Markdown/来源展示依赖 P2 的引用溯源事件。

---

## 已确认的技术选型

1. **认证方案**:JWT + Refresh Token(面向 Vue 前端用户登录场景)。
   - 说明:认证用的 API Key 与 LLM 调用的 DashScope API Key 是两类不同凭据——前者由本系统签发给用户访问 `/api`,后者是阿里云签发给后端调用大模型的计费凭证。当前需吊销换新的是后者。未来若开放 API 给第三方程序,再追加 API Key 机制。
2. **元数据库**:PostgreSQL + SQLAlchemy/SQLModel。
3. **Rerank**:云端 API(如 DashScope rerank 服务),无需本地 GPU。
4. **混合检索**:外挂 Elasticsearch + ik 中文分词,与 Milvus 向量结果 RRF 融合。
5. **CI/CD 引入节奏**:最小 CI 尽早起步(P0/P1 阶段即配置 GitHub Actions 跑 `ruff lint` + `pytest`);镜像推送/自动部署延后到 P3/P4。CI(自动化检查)与 CD(自动部署)分开引入。
6. **优先级**:维持 P0 → P4 顺序不变。

确认后,从 P0 开始逐阶段实施,每阶段结束前给出可验证的交付物。
