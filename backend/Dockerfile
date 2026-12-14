# ---- 阶段 1：构建前端静态产物 ----
FROM node:20-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---- 阶段 2：Python 运行镜像（API + SPA 同端口，plan.md Structure Decision）----
FROM python:3.12-slim
WORKDIR /srv

COPY backend/pyproject.toml ./
COPY backend/app ./app
COPY backend/alembic.ini ./
COPY backend/alembic ./alembic
COPY --from=web /web/dist ./static

RUN pip install --no-cache-dir .

ENV UPLOAD_DIR=/data/uploads \
    STATIC_DIR=/srv/static

EXPOSE 8080
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8080"]
