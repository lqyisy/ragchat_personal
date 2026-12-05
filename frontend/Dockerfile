# 前端镜像：多阶段构建
# 阶段 1：用 node 构建出静态文件 dist/
# 阶段 2：把 dist 拷进 nginx 镜像，最终镜像不含 node，体积很小

# ---- 阶段 1：构建 ----
FROM node:20-alpine AS builder
WORKDIR /app
COPY package.json ./
RUN npm config set registry https://registry.npmmirror.com && npm install
COPY . .
RUN npm run build

# ---- 阶段 2：运行 ----
FROM nginx:alpine
# 把构建产物拷到 nginx 默认静态目录
COPY --from=builder /app/dist /usr/share/nginx/html
# 用自定义 nginx 配置（含 SPA 回退 + /api 反代）
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
