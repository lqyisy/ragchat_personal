# Docker 和 CORS 学习笔记

> 自己学习过程中的理解记录，大白话为主，不一定专业严谨，主要帮自己理清概念。

---

## 一、Docker 相关

### 1. Docker Desktop、镜像、容器、配置文件到底啥关系？

一开始老绕晕，后来理清了：

- **Docker Desktop**：就是个"运行 Docker 的引擎/环境"，本身不持有任何服务。类比就是一个工地，光秃秃的，等着按图纸施工。
- **docker-compose.yml**：配置文件，"施工图纸"。描述要用哪些镜像、映射什么端口、挂什么数据卷、容器之间谁依赖谁。它本身不运行，只是描述。
- **镜像（image）**：打包好的"软件包"，别人做好了的或者你 build 出来的。类比 `pip install` 装好的包。
- **容器（container）**：镜像跑起来的实例，才是真正"运行中的服务"。类比 `import` 进来用的对象。

一条命令 `docker compose up -d` 干的事：读图纸 → 按图纸拉镜像 → 创建容器 → 启动容器。容器是 compose 按 yml **造出来的**，不是 compose 去"找已经存在的"。

### 2. 那三个 milvus 容器，compose 怎么知道本地有？

**它不知道，它就是创建者。** 我之前 `up` 过一次，那三个容器（etcd、minio、milvus）就是那次按 yml 造出来的。容器名 `milvus-standalone-etcd-1` 就是 compose 按规则起的（目录名-服务名-序号）。

`down` 会删容器，但**不删镜像、不删数据卷**。所以下次 `up` 时镜像还在本地，不用重新拉，直接拿本地镜像重建容器，快很多。

几个档位记一下：
- `docker compose stop`：只停不删容器
- `docker compose down`：删容器，留镜像和数据
- `docker compose down -v`：连数据卷一起删（Milvus 数据清空，慎用！）
- `docker compose down --rmi all`：连镜像一起删

### 3. Dockerfile 和 docker-compose.yml 的区别

- **Dockerfile**：描述"怎么把代码打包成镜像"。装啥依赖、拷啥文件、启动命令是啥。针对**自己的代码**，因为别人的软件官方已经打包成镜像了，不用我造。
- **docker-compose.yml**：描述"怎么把镜像跑成容器 + 编排多个容器"。可以跑别人的现成镜像（用 `image:`），也可以跑自己 build 的镜像（用 `build:` 指向 Dockerfile 所在目录）。

| 写法 | 含义 |
|---|---|
| `image: milvusdb/milvus:v2.5.4` | 拉现成镜像跑（别人的软件） |
| `build: ../backend` | 找那里的 Dockerfile 现场造镜像再跑（自己的代码） |

### 4. include 是啥？为啥要单独起 milvus 又能合并起？

我们项目有两层 compose：
```
deploy/
├── docker-compose.yml              ← 顶层：backend + frontend + include milvus
└── milvus-standalone/
    └── docker-compose.yml          ← 子层：只编排 milvus 三件套
```

顶层写了：
```yaml
include:
  - ./milvus-standalone/docker-compose.yml
```
意思就是"把这个子文件合并进来"。所以**完整部署只需 `cd deploy && docker compose up`，一条命令拉起全部 5 个容器**，不用单独再跑 milvus。

为啥这么拆：
- milvus 那套是官方模板，单独成文件方便升级时整体替换
- 开发期只想要个 milvus 测试（后端自己 uvicorn 跑），能单独 `cd milvus-standalone && docker compose up`
- 别同时用两种方式管同一批容器，会冲突

### 5. 多阶段构建是啥？（frontend/Dockerfile）

一个 Dockerfile 里写多个 `FROM`，每个 `FROM` 一个阶段，最后只把需要的东西拷到最终镜像。

前端这个最典型：
```dockerfile
# 阶段1 builder：用 node 编译 Vue → 产出 dist/
FROM node:20-alpine AS builder
RUN npm install && npm run build

# 阶段2 最终：换 nginx 当地基，只拷 dist/ 过来
FROM nginx:alpine
COPY --from=builder /app/dist /usr/share/nginx/html
```

灵魂是 `COPY --from=builder`——只拷 dist，不拷 node_modules、源码、node 本身。builder 阶段那一大堆用完即弃。

对比：
- 笨办法（不分阶段）：镜像里塞着 node + node_modules + 源码 + dist + nginx，500MB+
- 多阶段：最终镜像只有 nginx + dist，约 50MB

类比：在厨房烤好蛋糕，只把蛋糕装小盒寄出去，厨房留在原地扔掉。builder 就是厨房，dist 就是蛋糕。

### 6. Vue/React 源码浏览器为啥不能直接跑？

不管 Vue 还是 React，源码（`.vue` / `.jsx`）浏览器都不认识，必须先编译成纯 HTML/CSS/JS（即 `dist/`）才能跑。所以多阶段构建对**所有现代前端框架通用**——阶段1 node 编译，阶段2 nginx 托管 dist。

这也解释了为啥前端 Dockerfile 和后端不同：前端有"编译期"和"运行期"两阶段，后端 Python 没这个拆分。

开发期 `npm run dev` 能实时看效果，是 Vite 在背后实时编译喂给浏览器，不是浏览器直接跑 .vue。

### 7. nginx 在我们项目里的角色

nginx 藏在 frontend 镜像里（Dockerfile 阶段2 `FROM nginx:alpine`），不是独立容器。所以 docker-compose.yml 里没有 `nginx:` 这项，nginx 镜像是构建 frontend 时由 Dockerfile 的 `FROM` 触发拉取的。

frontend 镜像 = nginx 程序 + 前端静态文件 + nginx 配置，三者打成一个。

`frontend/nginx.conf` 是 nginx 的配置说明书，让它同时干三件事：
1. **托管前端**：`root` 指向静态文件，访问 `/` 返回 Vue 页面
2. **反代后端**：`location /api/` 转发到 `backend:8000`，实现同源绕 CORS
3. **SPA 回退**：`try_files ... /index.html`，Vue Router history 模式刷新 `/docs` 时回退到 index.html

### 8. 后端 lifespan 是啥？

FastAPI 里管"启动/关闭时要做的事"。结构就三段：
```
启动代码      # yield 前：uvicorn 接请求前跑一次（比如连 Milvus 建集合）
yield         # 应用挂起，处理请求
关闭代码      # yield 后：应用关闭时跑一次
```
我们项目启动段连 Milvus 建集合，保证"集合建好"发生在"接请求"之前。管应用级一次性初始化，不管请求级逻辑。

### 9. 踩过的坑：pymilvus 的 SequenceIterator

后端流式问答报错 `'SequenceIterator' object is not iterable`，一开始以为是 LLM 模型名/额度问题，绕了一大圈。真相是 **Milvus 检索**那行：
```python
for hit in hits:   # hits 是 SequenceIterator，不能直接 for
```
pymilvus 2.5 新版返回迭代器对象，要先 `list(hits)` 转一下。

教训：后端 chat.py 的 try/except 把异常吞成了笼统的"生成出错"，真正错在更早的检索阶段。以后定位要顺着调用链一层层测，别被表面报错误导。

### 10. Milvus 向量维度和一致性

当前维度 1024（text-embedding-v3 默认）。建集合、入库、查询三处都读同一个 `settings.embed_dim`，保证一致。

铁律：**入库和查询必须用同一个 embedding 模型**。换模型 = 全部文档重新向量化入库。就算两个模型都输出 1024 维也不能混用，因为语义空间不同，算相似度等于乱配。

---

## 二、CORS 跨域问题

### 1. 什么是"域"（Origin）

浏览器判断同源看三个：**协议 + 域名 + 端口**，全一样才算同源。

| 前端 | 后端 | 同源？ | 原因 |
|---|---|---|---|
| localhost:5173 | localhost:5173/api | ✅ | 端口同 |
| localhost:5173 | localhost:8000/api | ❌ | **端口不同** |
| localhost | 192.168.1.5 | ❌ | 域名不同 |
| http://a.com | https://a.com | ❌ | 协议不同 |

### 2. 什么是跨域问题

**浏览器的安全机制**：页面 JS 用 fetch/axios 请求一个不同源的地址时，浏览器会拦截。

我们项目如果没代理会这样：
```
前端页面 localhost:5173
    ↓ fetch('http://localhost:8000/api/documents')
浏览器发现：页面 5173，请求 8000，端口不同 → 跨域！拦截！
```
F12 Network 看到红色请求，控制台报：
```
blocked by CORS policy: No 'Access-Control-Allow-Origin' header...
```

### 3. 什么是 CORS

CORS = 跨域资源共享。浏览器的"开后门"机制：后端在响应里加个头声明"我允许某来源访问"，浏览器就不拦了。
```http
Access-Control-Allow-Origin: http://localhost:5173
```
我们后端 main.py 里有这段（开发期用）：
```python
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", ...])
```
这是"用 CORS 解决跨域"——后端主动放行。

### 4. 两种解决思路

| 方案 | 怎么做 | 在哪配 | 缺点 |
|---|---|---|---|
| A. CORS | 后端加响应头放行 | 后端 main.py | 要维护允许的源列表 |
| B. 同源代理 | 让前后端看起来同域 | Vite proxy / nginx | 无需后端配合，更干净 |

**我们用方案B**：既然跨域是因为端口不同，那让请求先发到"和前端同源的端口"，再由它内部转给后端，浏览器就看不出来了。

### 5. 开发期 vs 部署期的代理

前端代码写相对路径 `fetch('/api/documents')`，不写死后端地址。换环境自动适配：

**开发期（Vite 代理，无 nginx）：**
```
浏览器(5173) 发 /api/documents
    → localhost:5173/api/documents  和页面同源！浏览器放行
    → Vite 按 proxy 配置转给 localhost:8000（服务器内部事，浏览器不管）
    → FastAPI 处理
```
配置在 vite.config.js 的 `server.proxy`。

**部署期（nginx 代理，无 Vite）：**
```
浏览器(80) 发 /api/documents
    → localhost:80/api/documents  和页面同源！浏览器放行
    → nginx 按配置转给 backend:8000（容器间内部事，浏览器不管）
    → FastAPI 处理
```
配置在 frontend/nginx.conf 的 `location /api/`。

两者不会同时存在：开发用 Vite，部署用 nginx。Vite 和 nginx 干的是同一件事（转 /api 给后端），各管各阶段。

### 6. 为啥"前端代码一行不用改"

因为写的是相对路径 `/api`，没写 `localhost:8000`。相对路径会自动加上当前页面域：
- 开发期页面在 5173 → 请求变 5173/api → Vite 转给 8000
- 部署期页面在 80 → 请求变 80/api → nginx 转给 8000

如果写死 `fetch('http://localhost:8000/api')`，开发期就跨域（得靠后端 CORS 放行），部署到 Docker 后 `localhost:8000` 在用户浏览器里根本不存在（后端在容器里），直接挂。所以**相对路径 + 代理**是最优解。

### 7. 联调时怎么定位

F12 Network 面板看到红色请求 + "CORS" 字样，就是踩跨域坑了。我们项目设计上帮你避开了，正常不会遇到。真遇到了检查：开发期看 vite proxy，部署期看 nginx 的 /api 反代。
