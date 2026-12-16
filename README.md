# VulnFlow · 漏洞提单平台

渗透测试漏洞提单平台：管理员创建项目并签发临时 key；测试人员凭 key 免密登录提交漏洞工单（CVSS 3.1 自动算分、图文复现步骤）；测试人员之间完全隔离，管理员汇总查看全部工单。

需求与设计文档：[`docs/REQUIREMENTS.md`](docs/REQUIREMENTS.md) + [`specs/001-vuln-ticket-platform/`](specs/001-vuln-ticket-platform/)（spec / plan / data-model / contracts / quickstart / tasks）。

## 技术栈

Vue 3 + TypeScript + Element Plus + Tiptap ｜ FastAPI + SQLAlchemy 2.0 + Alembic ｜ PostgreSQL 16 ｜ Docker Compose 双容器（app + db）

## 快速开始

```bash
cp .env.example .env          # 修改 ADMIN_PASSWORD 等配置
docker compose up -d --build  # 首次构建约几分钟
# 打开 http://localhost:8080，用 .env 中的管理员账号登录
```

- 数据库结构与升级由启动命令自动执行（`alembic upgrade head`）
- 首个管理员账号仅在数据库为空时按 `.env` 创建一次
- 数据落卷：`pgdata`（数据库）、`uploads`（上传图片）—— 重建容器不丢数据
- key 明文以 Fernet 加密入库，管理员可在「密钥管理」点击 👁 回查完整 key；解密密钥来自环境变量 `KEY_ENCRYPTION_KEY`（**生产环境务必设置为随机值**，变更后旧密文无法解密）

### 演示数据（可选）

首次部署想直接看效果，可灌入演示数据：4 个项目、4 名测试人员（key 明文打印一次）、20 张打散到近 14 天的工单：

```bash
docker compose exec app python scripts/seed_demo.py
```

- 幂等：检测到同名项目即整体跳过，可安全重复执行
- 正式使用前在界面删除演示项目与吊销演示 key 即可（删除项目后其工单自动退出所有统计）
- 测试人员演示账号也可用打印出的 key 明文登录体验提单流程

## 本地开发（不依赖 compose）

```bash
# 1) 准备 Postgres（任意 5433 可达实例），配置 .env 的 DATABASE_URL
cd backend
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --port 8080 --reload   # API + /api/docs

# 2) 前端 dev server（另开终端）
cd frontend && npm install && npm run dev             # http://localhost:5173，/api 代理到 8080
```

生产构建：`cd frontend && npm run build`，产物由 FastAPI 同端口托管（容器内已自动）。

## 测试

```bash
cd backend && .venv/bin/pytest tests/          # 单元 + 契约（需 5433 测试库，自动重建 vulnflow_test）
cd frontend && npm test                        # CVSS 官方向量双端一致性
```

## 使用流程

1. **管理员**登录 → 新建项目 → 项目详情页「签发临时 key」（姓名 + 有效期，可同时授权多个项目）
2. 签发成功弹窗一次性展示 **key 明文 + 一键登录链接**，复制发给测试人员（关闭后无法找回，只能吊销重签）
3. **测试人员**点链接免密进入项目 → 提单（CVSS 向量选择器自动算分定级，复现步骤可粘贴截图）
4. 管理员在「工单汇总」查看项目全部工单；可随时吊销 key、增减授权、归档/删除项目

## 安全设计要点

- key 明文仅创建响应返回一次，库中只存 SHA-256 摘要（高熵凭证快速哈希）；管理员口令 argon2id
- 服务端会话表：key 吊销/过期/移除授权后，下一跳请求即失效
- 测试人员只能看到自己的工单；越权访问与「不存在」同响应（404），不泄露存在性
- 上传图片不开放静态目录，一律经鉴权接口读取；魔数校验 + 5MB 限制 + 白名单消毒
