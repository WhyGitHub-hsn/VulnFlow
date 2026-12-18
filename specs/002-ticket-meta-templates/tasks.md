---
description: "Tasks for feature implementation"
---

# Tasks: 提单 meta 区块与项目级模板管理

**Input**: Design documents from `/specs/002-ticket-meta-templates/`

**Prerequisites**: plan.md ✅、spec.md ✅、research.md ✅、data-model.md ✅、contracts/api.md ✅、quickstart.md ✅

**Tests**: 契约测试**已列入计划**（plan.md Technical Context / research D-10），每个用户故事先写测试（FAIL）后实现；前端 MetaFields 带 Vitest。

**Organization**: 按用户故事分组；本特性为存量系统增量，无独立 Setup 阶段，Foundational 即全部阻塞件。

## Format: `[ID] [P?] [Story] Description`

- **[P]**: 可并行（不同文件、无未完成依赖）
- **[Story]**: US1=meta 提交与展示 / US2=个人模板另存套用 / US3=管理员项目级模板 / US4=管理页与共享权限
- 契约口径见 `contracts/api.md`；权限矩阵见 `data-model.md`

## Path Conventions

- 后端：`backend/app/`（models / schemas / api / services）、迁移 `backend/alembic/versions/`、契约测试 `backend/tests/contract/`
- 前端：`frontend/src/`（api / components / views / router）、组件测试 `frontend/tests/`（沿用 001 布局）

---

## Phase 1: Foundational（阻塞全部用户故事）

**Purpose**: 迁移、实体、schema、校验器——所有故事共用，必须先完成

**⚠️ CRITICAL**: 用户故事实现前本阶段必须全部完成

- [X] T001 创建 alembic revision：`backend/alembic/versions/` 新增迁移——tickets 加 5 个 nullable meta 列（meta_source varchar(20)/meta_type varchar(20)/meta_product varchar(300)/meta_version varchar(300)/meta_product_ssg varchar(200)）+ 建 templates 表（id/project_id FK/name varchar(100)/owner_admin_id FK 可空/owner_key_id FK 可空/is_shared bool default false/5 个 meta 列/created_at/updated_at，CHECK 属主恰好其一非空）
- [X] T002 [P] `backend/app/models/tickets.py` 加 5 个 meta 列映射 + 常量 `META_SOURCE_INDEPENDENT="independent"`、`META_TYPE_PENTEST="pentest"`、`META_TYPE_ASSESSMENT="assessment"` 与标签映射 `META_SOURCE_LABELS_ZH`、`META_TYPE_LABELS_ZH`（沿用 SEVERITY_LABELS_ZH 惯例）
- [X] T003 [P] `backend/app/models/templates.py` 新建 Template 实体（data-model.md §templates：双可空属主 FK + CHECK、is_shared、project_id FK、meta 5 列、created_at/updated_at）
- [X] T004 `backend/app/models/__init__.py` 导出 Template 与 META_* 常量（依赖 T002、T003）
- [X] T005 [P] `backend/app/services/meta.py` meta 校验器：`validate_meta(payload) -> dict`——码字段 ∈ 合法集、三自由字段 `strip()` 判空（不改写存储值）、逐字段长度校验（300/300/200）超长 422、缺失/空白 400 中文逐字段提示（research D-3/D-4）
- [X] T006 [P] `backend/app/schemas/template.py` TemplateIn（name 1..100、shared: bool=False、meta: TicketMetaIn）与 TemplateOut（id/name/scope/shared/meta/created_by/is_mine/can_edit/can_delete/created_at/updated_at，contracts §2）
- [X] T007 `backend/app/schemas/ticket.py` 新增 TicketMetaIn/TicketMetaOut 并在 TicketIn/TicketOut 挂 `meta` 成员（嵌套对象，contracts §1）

**Checkpoint**: `uv run alembic upgrade head` 通过，模型可导入，校验器单测可跑——用户故事可开工

---

## Phase 2: User Story 1 — 提单表单填写并提交 meta 区块 (Priority: P1) 🎯 MVP

**Goal**: 工单携带五项 meta 提交、原样保存、详情页双角色展示；存量单显示「未填写」可补填

**Independent Test**: 一个 key 提交带 meta 的工单 → 详情页逐字符核对（含首尾空格/大小写），管理员视角一致；不依赖任何模板功能

### Tests for User Story 1

> 先写测试并确认 FAIL

- [X] T008 [P] [US1] 契约测试 `backend/tests/contract/test_ticket_meta.py`：①缺 meta/缺各字段/空白值 → 400 逐字段提示 ②`meta.product=" ZXEDM iEMS "`、`version` 首尾空格、SSG 中文混排 → 原样返回逐字符断言 ③超长 301 字符 → 422 不截断 ④PATCH 编辑可改 meta ⑤TicketOut.meta 结构完整 + 存量单 meta=null（contracts §1 全场景）

### Implementation for User Story 1

- [X] T009 [US1] `backend/app/api/tickets.py`：create/update 接入 `validate_meta`（403/授权逻辑不变，meta 校验在 CVSS 校验旁）、`_ticket_out` 带 meta（存量 NULL → None）（依赖 T005、T007）
- [X] T010 [P] [US1] `frontend/src/api/tickets.ts`：Ticket/TicketPayload 增加 `meta: TicketMeta | null`（新建五成员必填、编辑同）类型与透传
- [X] T011 [US1] `frontend/src/components/MetaFields.vue`：五字段复用组件——测评来源只读展示「独立测评」、测评类型 el-radio（渗透测试/安全评估）、三输入框不 trim 双向绑定、占位符用 spec 示例值、`expose validate()` 返回逐字段错误（research D-9）
- [X] T012 [US1] `frontend/src/views/TicketForm.vue`：表单顶部插入 meta 区块（MetaFields）；提交 payload 带 meta；编辑模式加载回填，`meta=null` 时显示「未填写」可补填（依赖 T010、T011）
- [X] T013 [US1] `frontend/src/components/TicketView.vue`：详情视图加 meta 展示区（来源/类型中文标签 + 三字段 `<pre>` 或等宽原样渲染防排版吞空格；null 显示「未填写」）——测试人员与管理员详情共用此组件，一处改动双端生效（依赖 T010）
- [X] T014 [P] [US1] 前端组件测试：MetaFields 必填校验与「值不被 trim」断言（沿用 001 Vitest 布局）

**Checkpoint**: 手动走 quickstart §A 全过；`test_ticket_meta.py` 全绿 → US1 独立可交付

---

## Phase 3: User Story 2 — 测试人员将 meta 另存为模板并一键套用 (Priority: P2)

**Goal**: key 身份可把当前 meta 存为个人模板，提单时从可用模板一键填充五字段，填充后可改

**Independent Test**: 一个 key 建模板 → 重进提单页套用 → 字段填充且可编辑；不依赖管理员与他人

### Tests for User Story 2

- [X] T015 [P] [US2] 契约测试 `backend/tests/contract/test_templates_us2.py`：①key POST 建 personal 模板（name/meta/shared=false）→ 201 且 `scope=personal/is_mine=true` ②GET 列表含自己的模板、不含他人任何模板 ③name 空白 → 400、meta 非法 → 400 ④重名模板可共存 ⑤未授权项目 → 403；项目不存在 → 404

### Implementation for User Story 2

- [X] T016 [US2] `backend/app/api/templates.py` 新建路由模块：`GET /projects/{pid}/templates`（key 视角完整派生过滤：own + is_shared + 项目级 + 属主 key 仍可用过滤，data-model 派生规则一次写全）与 `POST /projects/{pid}/templates` 的 key 分支（→ scope=personal）；挂载到 `backend/app/main.py`（依赖 T004、T006）
- [X] T017 [P] [US2] `frontend/src/api/templates.ts`：listTemplates(projectId)/createTemplate(projectId, data) 封装，Template 类型按 contracts §2
- [X] T018 [US2] `frontend/src/views/TicketForm.vue`：meta 区块头部加模板选择器（el-select 列可用模板，选中即覆盖五字段、仍可改）与「另存为模板」按钮（el-dialog：命名 + MetaFields 预填当前值，提交 createTemplate）；编辑模式隐藏模板操作（research D-9）（依赖 T011、T017）

**Checkpoint**: quickstart §B 全过；US1+US2 可独立交付（测试人员完整闭环）

---

## Phase 4: User Story 3 — 管理员创建项目级共享模板 (Priority: P2)

**Goal**: 管理员建项目级模板，项目全部测试人员可选可用；测试人员对其只读；管理员可删项目内模板（治理）

**Independent Test**: 管理员建模板 → 任一该项目 key 可见可套用且无管理入口；不依赖共享/编辑功能

### Tests for User Story 3

- [X] T019 [P] [US3] 契约测试 `backend/tests/contract/test_templates_us3.py`：①admin POST → `scope=project`（shared 恒 false）②key GET 列表含项目级模板 ③key PATCH/DELETE 项目级模板 → 404 ④admin DELETE 项目内任意模板 → 204 且不影响历史工单 meta（快照断言）⑤admin 视角 GET：项目级+已共享可见、他人私有不可见

### Implementation for User Story 3

- [X] T020 [US3] `backend/app/api/templates.py`：POST 加 admin 分支（→ scope=project，owner_admin_id）与 `DELETE /templates/{id}`（属主或任意 admin；key 删他人 → 404；共享/项目级逻辑按权限矩阵）（依赖 T016）
- [X] T021 [US3] `frontend/src/views/Templates.vue` 管理员视角首版：模板表格（名称/类型/创建者/meta 预览/创建时间）+ 新建对话框（命名 + MetaFields）+ 删除（确认弹窗）；`frontend/src/router/index.ts` 加 `/projects/:projectId/templates`（暂 admin 放行）；`frontend/src/views/admin/ProjectDetail.vue` 加「模板管理」入口链接（依赖 T017）

**Checkpoint**: quickstart §C 全过；管理员可统一下发项目模板

---

## Phase 5: User Story 4 — 项目模板管理页与共享权限控制 (Priority: P3)

**Goal**: 测试人员管理自己模板（编辑/共享开关/删除）；共享即时生效可撤销；key 失效模板随删；管理页双角色复用

**Independent Test**: 两个 key + 管理员配合验证共享、权限边界、级联清理全矩阵

### Tests for User Story 4

- [X] T022 [P] [US4] 契约测试 `backend/tests/contract/test_templates_us4.py`：①key PATCH 自己模板（name/meta/shared=true）→ 200；改他人共享模板 → 404 ②共享后他人 GET 可见可套用（列表断言）；取消共享后消失 ③key DELETE 他人共享模板 → 404 ④admin revoke key → 该 key 全部模板物理消失（含共享）；delete_key_record 同 ⑤过期 key（expires_at 设过去）→ 其模板从 GET 消失 ⑥全部操作后历史工单 meta 逐字符不变（快照终验）

### Implementation for User Story 4

- [X] T023 [US4] `backend/app/api/templates.py`：`PATCH /templates/{id}`（仅属主，name/meta/shared 可选传；非属主 404）（依赖 T020）
- [X] T024 [US4] `backend/app/api/admin.py`：`revoke_key` 与 `delete_key_record` 内联级联物理删除该 key 名下全部模板（同事务，research D-7）（依赖 T003）
- [X] T025 [US4] `frontend/src/views/Templates.vue` key 视角：自己的模板加编辑（对话框复用 MetaFields）/共享开关（el-switch 即时 PATCH）/删除；他人模板与项目级模板只读；`router/index.ts` key 放行该路由；`frontend/src/views/MyTickets.vue` 头部加「模板管理」入口（依赖 T021、T023）

**Checkpoint**: quickstart §D 全过 → 四个故事全部交付

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: 回归、验证与文档收口

- [X] T026 后端全量回归：`cd backend && uv run pytest`——001 既有契约测试（工单/权限隔离/上传/富文本）零回归 + 002 新测试全绿
- [X] T027 前端全量：`npm run build`（类型检查）+ Vitest 全绿；手工核对提单页 meta 区块排版与 TicketView 原样渲染在窄屏不破版
- [X] T028 按 `specs/002-ticket-meta-templates/quickstart.md` 完整人工过一遍 A–E 清单，重点核对 4 条「立即停」失败信号（首尾空格修剪/快照变化/他人私有可见）

---

## Dependencies & Execution Order

### Phase Dependencies

- **Foundational (Phase 1)**: 无外部依赖，立即开工；**阻塞全部用户故事**
- **US1 (Phase 2)**: 依赖 Foundational；不依赖其他故事 🎯 MVP
- **US2 (Phase 3)**: 依赖 Foundational（templates 表+schema）；GET/POST 端点不依赖 US1 代码（T018 的选择器在 TicketForm，与 US1 的 T012 同文件——顺序执行）
- **US3 (Phase 4)**: 依赖 US2 的 T016（同文件追加分支）；T021 依赖 T017
- **US4 (Phase 5)**: 依赖 T016/T020（同文件）与 T021（同页面）；T024 依赖 T003
- **Polish (Phase 6)**: 依赖全部故事完成

### 同文件冲突提示（勿并行）

- `backend/app/api/templates.py`：T016 → T020 → T023 严格串行
- `frontend/src/views/TicketForm.vue`：T012 → T018 串行
- `frontend/src/views/Templates.vue`：T021 → T025 串行

### Parallel Opportunities

- Foundational：T002/T003/T005/T006/T007 可并行（T001 迁移独立、T004 收口）
- 各故事契约测试（T008/T015/T019/T022）均标 [P]，可与该故事实现并行起草（先 FAIL 后实现）
- T010/T013（前端 api 与 TicketView）与后端 T009 可并行
- T014 与 T017 可并行

---

## Implementation Strategy

### MVP First（仅 US1）

1. Phase 1 Foundational 全部完成
2. Phase 2 US1 → `test_ticket_meta.py` 全绿 + quickstart §A 手工过
3. **STOP 验证**：此时工单已带 meta，可先部署演示（模板侧对用户透明）

### Incremental Delivery

1. Foundational → US1（MVP：meta 落库与展示）
2. + US2（测试人员效率闭环：另存/套用）→ 验证
3. + US3（管理员统一口径：项目级模板）→ 验证
4. + US4（治理与协作：管理页/共享/级联）→ 验证
5. Polish 回归 → 交付

### Notes

- 契约测试一律先写先跑（FAIL）再实现；越权断言口径 = 404（不泄露存在性）
- key 失效过滤逻辑在 T016 一次写全，US4 只补级联与测试——避免改两处过滤
- 每个 Phase 的 Checkpoint 处 commit 一次
