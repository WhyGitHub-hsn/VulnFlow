# ---- 阶段 1：构建前端静态产物 ----
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
# 可通过构建参数切换 npm 镜像源（受限网络下如 ZTE Artifactory / npmmirror）
ARG NPM_REGISTRY=https://registry.npmjs.org
RUN npm ci --registry="${NPM_REGISTRY}"
COPY frontend/ ./
RUN npm run build

# ---- 阶段 2：Python 运行镜像（API + SPA 同端口，plan.md Structure Decision）----
FROM python:3.12-slim
WORKDIR /srv

COPY backend/pyproject.toml ./
COPY backend/app ./app
COPY backend/scripts ./scripts
COPY backend/alembic.ini ./
COPY backend/alembic ./alembic
COPY --from=web /web/dist ./static

# 可通过构建参数切换 PyPI 镜像源（默认官方源；受限网络下可传
# PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple 等）
ARG PIP_INDEX_URL=https://pypi.org/simple
RUN pip install --no-cache-dir --index-url "${PIP_INDEX_URL}" .

ENV UPLOAD_DIR=/data/uploads \
    STATIC_DIR=/srv/static

EXPOSE 8080
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8080"]
