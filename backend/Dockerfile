# 后端镜像
FROM python:3.11-slim

# 设工作时区，避免日志时间不对
ENV TZ=Asia/Shanghai

WORKDIR /app

# 先单独拷贝依赖文件，利用 Docker 分层缓存：依赖不变时这层不会重装
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.org/simple

# 再拷代码（代码变动不会让上面的 pip install 失效）
COPY . .

EXPOSE 8000

# uvicorn 启动；--host 0.0.0.0 让容器外可访问
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
