# 校园二手书交易平台 运行镜像
# 构建：docker build -f deploy/Dockerfile -t campus-books:2.0 .
# 运行：docker compose -f deploy/docker-compose.yml up --build

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Asia/Shanghai

WORKDIR /app

# 先装依赖，利用镜像层缓存
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY . /app

# 上传目录需要在容器内可写
RUN mkdir -p /app/app/static/uploads/thumbs

EXPOSE 5000

# 等待 db 就绪由 docker-compose 的 healthcheck 负责
CMD ["waitress-serve", "--listen=0.0.0.0:5000", "run:app"]
