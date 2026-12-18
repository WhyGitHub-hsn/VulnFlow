# Implementation Plan: 提单 meta 区块与项目级模板管理

**Branch**: `002-ticket-meta-templates` | **Date**: 2026-12-18 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/002-ticket-meta-templates/spec.md`

## Summary

为漏洞工单增加 meta 测评上下文（测评来源固定「独立测评」、测评类型渗透测试/安全评估二选一、产品名称/发现研发版本/产品SSG 三项严格原样输入），随工单以值快照持久化并在详情页展示；meta 可另存为项目内模板，管理员建项目级模板全员可用，测试人员私有模板可选共享；项目内统一模板管理页按「可用即可见」展示，编辑仅属主、删除属主+管理员、key 失效模板随删。技术方案：tickets/templates 增量迁移 + 4 个模板 REST 端点 + 工单 schema 嵌套 meta + MetaFields 复用组件与双角色模板管理页，无新容器、无新依赖。

## Technical Context

**Language/Version**: 后端 Python 3.12 + FastAPI（沿用 001）；前端 TypeScript + Vue 3

**Primary Dependencies**: FastAPI、SQLAlchemy 2.0 + Alembic、Pydantic v2、Element Plus、Pinia + Vue Router + Vite（全部已有，零新增）

**Storage**: PostgreSQL 16+（沿用）；tickets 加 5 个 meta 列（nullable 兼容存量），新建 templates 表；上传/会话/计数器结构不变

**Testing**: 后端 pytest + httpx（契约：meta 校验/原样保留/模板权限矩阵/快照不变性/key 级联）；前端 Vitest（MetaFields）；端到端按 quickstart.md

**Target Platform**: Linux 服务器，Docker Compose（app + postgres 双容器，不变）

**Project Type**: web application（SPA + REST API 单体，增量迭代）

**Performance Goals**: 模板列表单项目 ≤ 100 条加载 < 500ms；套用模板填充 ≤ 3 次点击（SC-001）

**Constraints**: meta 三自由字段逐字符原样存储展示（不 trim/不转大小写/不截断）；模板编辑仅属主；key 吊销/删记录级联删模板；已提交工单 meta 与模板完全解耦；存量工单 meta=null 显示「未填写」；界面中文

**Scale/Scope**: 管理员 1–5 人，每项目测试人员 1–10 人、模板各 ≤ 100 条；单仓库增量（backend/ + frontend/ 各改一层）

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- `.specify/memory/constitution.md` 仍为未填写模板（001 时已确认）：无强制门槛 → **PASS（附条件）**
- 条件：沿用 001 已自律的最小原则集——单体 + 2 容器不变、权限边界纳入契约测试、YAGNI（不建共享明细表/不建套用端点/不做模板审计）
- **Phase 1 设计后复检**：PASS——无新增中间件/服务/依赖；权限矩阵全组合进契约测试（research D-10）；复杂度无违规项（Complexity Tracking 留空）

## Project Structure

### Documentation (this feature)

```text
specs/002-ticket-meta-templates/
├── plan.md              # 本文件
├── research.md          # Phase 0：D-1..D-11 设计决策
├── data-model.md        # Phase 1：meta 列与 templates 实体、权限矩阵、派生规则
├── quickstart.md        # Phase 1：端到端验证清单
├── contracts/
│   └── api.md           # Phase 1：工单 meta 扩展 + 模板端点契约
└── tasks.md             # /speckit-tasks 阶段产出（本命令不创建）
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── models/
│   │   ├── tickets.py        # +5 meta 列 + META_* 枚举常量/标签映射
│   │   └── templates.py      # 新增：模板实体（双属主 FK + CHECK + is_shared）
│   ├── schemas/
│   │   ├── ticket.py         # TicketIn/TicketOut + 嵌套 TicketMetaIn/Out
│   │   └── template.py       # 新增：TemplateIn/TemplateOut
│   ├── api/
│   │   ├── tickets.py        # create/update 校验 meta 必填+原样；_ticket_out 带 meta
│   │   └── templates.py      # 新增：list/create/patch/delete + 权限矩阵 + key 失效过滤
│   ├── services/
│   │   └── meta.py           # 新增：meta 校验（必填/长度/判空不截断）
│   ├── api/admin.py          # revoke_key / delete_key_record 内联级联删模板（D-7）
│   └── models/__init__.py    # 导出新常量与实体
├── alembic/versions/xxx_ticket_meta_and_templates.py   # 单 revision
└── tests/contract/
    ├── test_ticket_meta.py             # 必填/原样/快照不变性
    └── test_templates.py               # 权限矩阵/共享/级联/过期过滤

frontend/
├── src/
│   ├── api/
│   │   ├── tickets.ts        # Ticket 接口 +meta；TicketPayload +meta
│   │   └── templates.ts      # 新增：模板 API 封装
│   ├── components/
│   │   └── MetaFields.vue    # 新增：五字段复用组件（表单/管理弹窗共用）
│   ├── views/
│   │   ├── TicketForm.vue    # meta 区块 + 套用模板 + 另存为模板
│   │   ├── MyTickets.vue     # +「模板管理」入口
│   │   ├── Templates.vue     # 新增：双角色模板管理页
│   │   └── admin/ProjectDetail.vue  # +「模板管理」入口链接
│   └── router/index.ts       # + /projects/:projectId/templates（双角色放行）
└── tests/（MetaFields 校验与原样提交）

docker-compose.yml / .env      # 不变
```

**Structure Decision**: 完全沿用 001 单体结构（backend app 分层 models/schemas/api/services + frontend views/components/api），本特性是纯增量：1 张新表 + 1 个新路由模块 + 1 个新组件 + 1 个新页面；部署拓扑不变（2 容器 2 卷）。

## Complexity Tracking

> Constitution Check 无违规，本表留空。

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| — | — | — |
