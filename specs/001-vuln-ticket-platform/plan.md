# Implementation Plan: 漏洞提单平台（VulnFlow）

**Branch**: `001-vuln-ticket-platform` | **Date**: 2026-12-14 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-vuln-ticket-platform/spec.md`

## Summary

渗透测试漏洞提单平台：管理员创建项目并签发可授权多项目的临时 key；测试人员凭 key 免密登录、在被授权项目内提交含 CVSS 3.1 自动算分与图文复现步骤的漏洞工单；测试人员之间完全隔离，管理员汇总查看全部工单。技术方案：Vue 3 SPA + FastAPI 单体后端 + PostgreSQL，DB 会话表支撑 key 即时吊销，Docker Compose 双容器一键部署，后端同容器服务 SPA 静态资源。

## Technical Context

**Language/Version**: 后端 Python 3.12 + FastAPI（最新稳定）；前端 TypeScript + Vue 3

**Primary Dependencies**: FastAPI、SQLAlchemy 2.0 + Alembic、Pydantic v2、argon2-cffi（管理员口令哈希）、Tiptap（图文混排编辑器）、Element Plus（中文组件库）、Pinia + Vue Router + Vite、uvicorn

**Storage**: PostgreSQL 16+（业务表 + 服务端会话表 + 每项目工单序号计数器）；上传图片存 compose 卷目录，元数据入库

**Testing**: 后端 pytest + httpx（单元：CVSS 官方向量/校验；契约：API 与权限隔离）；前端 Vitest + Vue Test Utils（组件：CvssSelector）；端到端按 quickstart.md 手动清单

**Target Platform**: Linux 服务器，Docker Compose，内网单机

**Project Type**: web application（SPA + REST API 单体）

**Performance Goals**: 单项目 500 张工单列表打开 < 2s；≥50 并发在线，工单编号无冲突、无跳号、提交无丢失

**Constraints**: key 明文仅创建时展示一次、库中只存不可逆摘要；会话随 key 吊销/过期即时失效；测试人员工单强隔离；管理员口令使用慢哈希；上传图片不公开静态目录、一律经鉴权接口读取；界面中文

**Scale/Scope**: 管理员 1–5 人，每项目测试人员 1–10 人，目标并发 ≥50；单仓库（backend/ + frontend/ + 部署编排）

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- `.specify/memory/constitution.md` 为未填写的空模板：无已批准原则，无强制门槛 → **PASS（附条件）**
- 条件 1：research.md **D-11** 给出最小原则建议集（安全默认 / YAGNI / 关键路径测试优先 / 一键部署 / 中文界面），待用户以 `/speckit-constitution` 批准后对后续特性生效
- 条件 2：本特性设计以建议集自律：单体 + 2 容器（无多余中间件）、鉴权与隔离纳入契约测试、CVSS 用官方向量测试
- **Phase 1 设计后复检**：PASS —— 未引入建议集之外的复杂度（无微服务、无消息队列、无缓存层；理由见 Complexity Tracking：无违规项）

## Project Structure

### Documentation (this feature)

```text
specs/001-vuln-ticket-platform/
├── plan.md              # 本文件
├── research.md          # Phase 0：技术决策与理由
├── data-model.md        # Phase 1：实体、关系、状态机、编号算法
├── quickstart.md        # Phase 1：端到端验证清单
├── contracts/
│   └── api.md           # Phase 1：REST 契约
└── tasks.md             # /speckit-tasks 阶段产出（本命令不创建）
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── main.py                # FastAPI 入口：路由挂载 + SPA 静态资源 + 启动时管理员初始化
│   ├── core/
│   │   ├── config.py          # 环境变量配置（.env）
│   │   ├── security.py        # 会话签发/校验、argon2 口令哈希、key 生成与 SHA-256 摘要
│   │   └── cvss.py            # CVSS 3.1 解析、算分、等级映射（后端权威计算）
│   ├── models/                # SQLAlchemy ORM：admin_users, projects, api_keys,
│   │                          #   key_project_grants, sessions, tickets, uploads, project_counters
│   ├── schemas/               # Pydantic 请求/响应模型
│   ├── api/                   # 路由：auth.py / admin.py / projects.py / tickets.py / uploads.py
│   └── services/              # 编号分配、授权检查、上传校验、HTML 消毒
├── alembic/                   # 数据库迁移
├── tests/
│   ├── unit/                  # CVSS 官方测试向量、字段校验、消毒白名单
│   └── contract/              # API 契约测试 + 隔离/越权/吊销即时生效测试
├── pyproject.toml
└── Dockerfile

frontend/
├── src/
│   ├── api/                   # 接口封装（fetch + 会话 cookie）
│   ├── router/                # 路由与角色守卫
│   ├── stores/                # Pinia：当前会话身份、已选项目
│   ├── views/
│   │   ├── Login.vue          # key 登录 + 管理员登录
│   │   ├── ProjectSelect.vue  # 多项目选择页
│   │   ├── TicketForm.vue     # 提单表单
│   │   ├── MyTickets.vue      # 我的工单列表
│   │   ├── TicketDetail.vue   # 工单详情（双角色复用）
│   │   └── admin/             # Projects.vue / ProjectDetail.vue（签 key）/ Keys.vue /
│   │                          #   TicketList.vue（项目汇总）
│   └── components/
│       ├── CvssSelector.vue   # AV/AC/PR/UI/S/C/I/A 选择器，实时算分与等级
│       └── StepsEditor.vue    # Tiptap 图文混排，粘贴/上传图片走 uploads 接口
├── tests/                     # Vitest：CvssSelector 与官方向量一致、编辑器上传联动
├── package.json
└── vite.config.ts

docker-compose.yml             # db（postgres）+ app（backend 镜像）
.env.example                   # ADMIN_USERNAME/ADMIN_PASSWORD、会话密钥、端口、卷路径
```

**Structure Decision**: 前后端源码分离；运行时合并为**单应用镜像**——多阶段构建（Node 阶段产出 SPA 静态文件 → Python 阶段由 FastAPI/StaticFiles 同端口服务 API 与前端）。共 2 个容器（app + postgres）与 2 个卷（pgdata、uploads）。不引入 nginx/反向代理层：内网小规模下 Starlette StaticFiles 足够，组件越少部署与排障越简单；后续需要 TLS 时在 compose 外加一层即可。

## Complexity Tracking

> Constitution Check 无违规，本表留空。

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| — | — | — |
