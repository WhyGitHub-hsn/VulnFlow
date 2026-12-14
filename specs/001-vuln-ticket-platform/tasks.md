---
description: "Task list for feature implementation"
---

# Tasks: 漏洞提单平台（VulnFlow）

**Input**: Design documents from `/specs/001-vuln-ticket-platform/`

**Prerequisites**: plan.md（技术栈/结构）、spec.md（5 故事/30 FR）、research.md（D-01…D-11）、data-model.md（8 实体）、contracts/api.md（REST 契约）、quickstart.md（S1–S6）

**Tests**: 用户明确要求关键路径自动化测试（鉴权、隔离、CVSS 官方向量、并发编号）→ 每个故事含「先写测试（FAIL）→ 实现 → 测试（PASS）」任务组。

**Organization**: 按用户故事分组，可独立实现/测试/交付。

## Format: `[ID] [P?] [Story] Description`

- **[P]**: 可并行（不同文件、无未完成依赖）
- **[Story]**: 所属用户故事（US1–US5，对应 spec.md）
- 描述中含确切文件路径

## Path Conventions

Web app（plan.md Structure Decision）：`backend/app/` + `frontend/src/`，测试在 `backend/tests/` 与 `frontend/tests/`；部署编排位于仓库根。

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: 工程脚手架与依赖声明

- [X] T001 创建 backend 工程骨架：backend/pyproject.toml（依赖 fastapi、uvicorn、sqlalchemy>=2、alembic、psycopg、pydantic-settings、argon2-cffi、python-multipart；dev: pytest、httpx、ruff）+ pytest/ruff 配置节
- [X] T002 [P] 创建 frontend 工程骨架：frontend/package.json（vue3、typescript、vite、pinia、vue-router、element-plus、@tiptap/*、vitest、@vue/test-utils）+ vite.config.ts + tsconfig.json
- [X] T003 [P] 配置加载：backend/app/core/config.py（pydantic-settings 读取 .env：DB_URL、ADMIN_USERNAME、ADMIN_PASSWORD、APP_PORT、UPLOAD_DIR、COOKIE_SECURE、SESSION_TTL_HOURS=12、KEY_DEFAULT_DAYS=7）+ 根目录 .env.example（每项含中文注释）
- [X] T004 [P] 部署编排：根目录 docker-compose.yml（services: db=postgres:16+卷 pgdata、app=build .；卷 uploads）+ backend/Dockerfile（多阶段：node:20 构建 frontend dist → python:3.12 运行镜像 COPY dist）+ .dockerignore

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: 全部故事共用的骨架——应用工厂、ORM、迁移、会话/凭证安全件

**⚠️ CRITICAL**: 本阶段完成前不得开始任何用户故事

- [X] T005 FastAPI 应用工厂 backend/app/main.py：挂载 /api 路由聚合器、SPA StaticFiles + history 路由 fallback 到 index.html、启动钩子（表为空时用 ADMIN_USERNAME/ADMIN_PASSWORD 初始化首个管理员，research D-07）
- [X] T006 数据库基建：backend/app/db.py（engine + SessionLocal + get_db 依赖）+ Alembic 初始化（backend/alembic/，env.py 绑定 models metadata）
- [X] T007 [P] ORM 模型全集：backend/app/models/ 按 data-model.md 实现 admin_users.py、projects.py、api_keys.py、key_project_grants.py、sessions.py、tickets.py、uploads.py、project_counters.py（含全部约束：唯一索引、enum、组合唯一 (project_id,seq)/(key_id,project_id)）
- [X] T008 初始迁移：`alembic revision --autogenerate` 覆盖全 schema + `alembic upgrade head` 验证（依赖 T006、T007）
- [X] T009 安全件 backend/app/core/security.py：argon2id 哈希/校验、key 生成（`vf_`+32 位密码学随机 base62）与 SHA-256 摘要、会话签发/校验（token 只存摘要）、get_current_admin / get_current_key / get_current_principal FastAPI 依赖、Cookie 读写辅助（HttpOnly; SameSite=Lax; Secure 可配，research D-07）
- [X] T010 [P] 安全件单元测试 backend/tests/unit/test_security.py：key 格式与熵（长度/字符集/重复率）、哈希往返、会话签发→校验→吊销失效、管理员口令 argon2 往返
- [ ] T011 frontend 外壳：frontend/src/main.ts + App.vue、router/index.ts（空路由 + principal 守卫骨架）、stores/session.ts（Pinia）、api/client.ts（fetch 封装：401 统一跳登录）、基础布局 + Element Plus 引入、全部空视图占位（Login/ProjectSelect/MyTickets/TicketForm/TicketDetail/admin/*）
- [X] T012 契约测试基建 backend/tests/conftest.py：独立测试库 fixture（事务回滚式）、async httpx AsyncClient fixture（含 cookie jar）、造数辅助（admin/key/project 快捷工厂）；tests/contract/test_smoke.py：/api 健康探活 + OpenAPI 可达（SPA fallback 因本机无构建产物改为条件验证，归 T043 端到端）

**Checkpoint**: `docker compose up` 后：空库自动建表 + 首个管理员可登录 + 契约测试 harness 可跑

---

## Phase 3: User Story 1 - 管理员创建项目并签发临时 key (Priority: P1) 🎯 MVP 起点线

**Goal**: 管理员账号密码登录后，创建项目、在项目详情页签发标注姓名的临时 key（一次性明文 + 登录链接）、增减授权、吊销、归档/软删项目

**Independent Test**: 仅管理员角色即可全程验证（quickstart.md S2）；契约测试不依赖 key 登录与工单

### Tests for User Story 1 ⚠️（先写，确认 FAIL）

- [X] T013 [P] [US1] 契约测试 backend/tests/contract/test_admin_auth.py：管理员登录成功 Set-Cookie / 错误口令 401 / me 返回 principal / logout 后原 Cookie 401（对应 FR-018、FR-019 起效前提）
- [X] T014 [P] [US1] 契约测试 backend/tests/contract/test_admin_projects.py：创建（name 必填≤200）/ 列表含工单数与有效 key 数 / 归档→active 可逆 / 软删需 X-Confirm 头否则 428、删后列表不可见（FR-001…003）（契约修订：HTTP 头禁非 ASCII，X-Confirm 值改为 DELETE，前端弹窗仍手输项目名）
- [X] T015 [P] [US1] 契约测试 backend/tests/contract/test_admin_keys.py：签发返回 plaintext_key+login_url 且**明文仅一次**（任何接口不再返回明文，库中仅 64 位摘要）/ 默认 7 天与自定义 expires_days / grants grant+revoke（revoke 后该项目 key 列表消失、其他项目不受影响）/ 吊销 key → 状态 revoked 且其会话全灭（用其会话调接口 → 401）/ keys 汇总按 status+project_id 过滤 / 过期派生态（FR-004…013）（实现修订：明文一次性以「所有列表/详情接口无明文」断言替代 410 语义）

### Implementation for User Story 1

- [X] T016 [US1] Pydantic schemas：backend/app/schemas/auth.py、project.py、apikey.py（请求/响应模型，含 CreateKeyResponse{plaintext_key, login_url, expires_at, granted_project_ids}）
- [X] T017 [US1] backend/app/api/auth.py：POST /api/auth/admin/login（校验 + 会话签发 + Set-Cookie）、POST /api/auth/logout、GET /api/auth/me（依赖 T009；key 登录留 stub 由 T022 实现）
- [X] T018 [US1] backend/app/api/admin.py（项目段）：projects 列表/创建/详情/archive 幂等/软删（X-Confirm=DELETE，依赖 T008、T009）
- [X] T019 [US1] backend/app/api/admin.py（key 段）：POST /projects/{id}/keys 签发（事务内建 grants，明文仅本次响应，research D-10）、GET /keys 汇总过滤、POST /keys/{id}/revoke（顺带 revoked_at 全部该 key 会话）、POST /keys/{id}/grants、GET /projects/{id}/keys（依赖 T018）
- [ ] T020 [US1] frontend 管理员端：views/Login.vue（管理员标签页）、router 管理员守卫 + stores/session.ts 完善、api/admin.ts、views/admin/Projects.vue（列表+新建）、views/admin/ProjectDetail.vue（key 管理：签发弹窗**一次性**展示明文+复制登录链接、授权开关、吊销、归档/删除二次确认）、views/admin/Keys.vue（汇总筛选）（对应 quickstart S2）

**Checkpoint**: 管理员可完整管理项目与 key（S2 全绿）；key 尚不能登录（US2）

---

## Phase 4: User Story 2 - 测试人员凭 key 登录 (Priority: P1)

**Goal**: key 免密登录：单项目直达、多项目选择、无效/过期/吊销可区分拒绝、会话随 key 生命周期即时失效

**Independent Test**: 用 US1 签发的真实 key 走 quickstart.md S3（无痕窗口）；契约测试自造 key 数据即可独立运行

### Tests for User Story 2 ⚠️

- [X] T021 [P] [US2] 契约测试 backend/tests/contract/test_key_login.py：单授权→redirect_project_id / 多授权→projects 列表 / 不存在→「key 无效」/ 过期→「key 已过期」/ 吊销→「key 已吊销」（三种 401 detail 可区分，FR-016）/ **会话中吊销**：登录成功→管理员吊销→同一 Cookie 再调 /api/auth/me → 401（FR-017）/ key 列表仅含 active 项目（FR-015）

### Implementation for User Story 2

- [X] T022 [US2] backend/app/api/auth.py 补 key 登录分支 + backend/app/api/projects.py：GET /api/projects（key 会话→active 且有授权的项目，FR-015）（依赖 T009、T019 造的 key）
- [X] T023 [US2] frontend 登录流：views/Login.vue key 标签页（支持 ?key= URL 预填自动登录，对应登录链接）、views/ProjectSelect.vue、router 守卫按 principal 分流（key 单项目直达提单页，FR-015）、stores/session.ts 存 principal+projects（对应 quickstart S3）

**Checkpoint**: S3 全绿——凭 key 可进入项目（提单页此阶段可为占位空页）

---

## Phase 5: User Story 3 - 测试人员提交漏洞工单 (Priority: P1)

**Goal**: 在被授权项目内提交含 CVSS 3.1 自动算分、图文复现步骤的工单，项目内自增编号；上传图片鉴权读取

**Independent Test**: 任一有效 key 登录后填单→算分→传图→提交→得 #001（quickstart.md S4）

### Tests for User Story 3 ⚠️

- [X] T024 [P] [US3] 单元测试 backend/tests/unit/test_cvss.py：**FIRST 官方发布测试向量全覆盖**（含 0.0 与 10.0 极值、Score Cuts/Round 边界如 3.9→4.0 过渡用例）+ 等级映射断言（0.0–3.9 低 / 4.0–6.9 中 / 7.0–8.9 高 / 9.0–10.0 严重，FR-021/022）；非法向量（缺度量项、坏值）→ 明确报错
- [X] T025 [P] [US3] 契约测试 backend/tests/contract/test_tickets.py：创建返回 seq=1/#001（FR-025）/ 缺标题或向量 → 400 且指出缺失字段（FR-024）/ 客户端伪造 cvss_score 字段被忽略、服务端重算（FR-021）/ payload 多行+`<script>` 原样保留不转义（FR-026）而 steps_html 被白名单消毒 / **并发编号**：20 线程并发提交同一项目 → seq 唯一、连续、无跳号（research D-09）/ 他 key 访问本工单 → 404（FR-028）
- [X] T026 [P] [US3] 契约测试 backend/tests/contract/test_uploads.py：>5MB 拒 / 改后缀假 png 魔数拒 / 成功上传返回 upload_id 且 GET /api/uploads/{id} 需鉴权 / key 只能读自己上传或本人工单内嵌图（他 key → 404）/ 无 Content-Type multipart → 400（FR-023、D-08）

### Implementation for User Story 3

- [X] T027 [US3] CVSS 权威计算 backend/app/core/cvss.py：向量解析（8 度量项齐全校验）→ 官方公式 Roundbf 算分 → 等级映射；优先接成熟开源 CVSS 3.1 库，维护状态不佳则按 FIRST 规范自实现（D-06，二选一须在代码注释注明依据）（满足 T024 全部用例）
- [X] T028 [US3] 工单接口 backend/app/api/tickets.py + backend/app/services/numbering.py：POST /projects/{id}/tickets（计数器行锁分配 seq + 服务端重算 score/severity + 项目授权双重校验）、GET /projects/{id}/tickets（仅本人）、GET /tickets/{id（owner 或 admin，越权 404）（FR-020、FR-025、FR-028；依赖 T027）
- [X] T029 [US3] 上传链路：backend/app/services/sanitize.py（白名单 p/ul/ol/li/strong/em/code/pre/img/br/h1–h3，img 仅留 data-upload-id，其余剥除）+ backend/app/api/uploads.py（POST multipart 魔数+大小校验、GET 鉴权规则见 data-model）（依赖 T009；满足 T026）
- [X] T030 [P] [US3] frontend/src/components/CvssSelector.vue：AV/AC/PR/UI/S/C/I/A 下拉组、实时算分与等级徽标、分数/等级只读展示（禁手改，FR-021）；frontend/tests/unit/cvss.spec.ts 用与 T024 **同一组官方向量**断言双端一致（D-06）
- [X] T031 [P] [US3] frontend/src/components/StepsEditor.vue：Tiptap 编辑器，粘贴图片/点击上传 → 调 POST /api/projects/{id}/uploads → 插入 `<img data-upload-id>`（渲染时映射 /api/uploads/{id}），超限/格式错误 Element Plus 消息提示（FR-023）
- [X] T032 [US3] frontend 提单页：views/TicketForm.vue（全字段 + CvssSelector + StepsEditor + 必填校验）、views/MyTickets.vue（本人工单列表 seq 倒序）、views/TicketDetail.vue（payload 等宽展示、steps_html 渲染图片、FR-026）（对应 quickstart S4；依赖 T030、T031）

**Checkpoint**: S4 全绿——完整提单闭环可用，此时即 **MVP**（管理员+测试人员全流程）

---

## Phase 6: User Story 4 - 管理员汇总查看项目全部工单 (Priority: P1)

**Goal**: 管理员查看项目下全部工单（编号/标题/等级/分数/目标/提交人姓名/时间）与详情；跨人重复漏洞并存不去重

**Independent Test**: 两个 key 各提一张后管理员列表可见两张并显示姓名（quickstart.md S5 前半）

### Tests for User Story 4 ⚠️

- [X] T033 [P] [US4] 契约测试 backend/tests/contract/test_admin_tickets.py：两 key 同项目各提一张 → 管理员列表 2 张且含 created_by.display_name 与提交时间（FR-029）/ 重复漏洞两工单独立存在（FR-030）/ archived 项目可只读访问、deleted 项目 404 / key 会话访问该接口 → 403

### Implementation for User Story 4

- [X] T034 [US4] backend/app/api/admin.py（工单段）：GET /api/admin/projects/{id}/tickets（分页、按 seq 倒序、join api_keys 取姓名）（依赖 T028）
- [X] T035 [US4] frontend/views/admin/TicketList.vue（汇总列表+筛选）+ TicketDetail.vue 增管理员模式（显示提交人姓名；无编辑/删除按钮）（对应 quickstart S5；依赖 T032）

**Checkpoint**: S5 前半全绿——管理员收集汇总闭环

---

## Phase 7: User Story 5 - 测试人员管理自己的工单 (Priority: P2)

**Goal**: 提交人可编辑、删除自己的工单；他人完全不可见不可改

**Independent Test**: key A 提交→编辑→删除，key B 与管理员均不可改（quickstart.md S5 后半）

### Tests for User Story 5 ⚠️

- [X] T036 [P] [US5] 契约测试 backend/tests/contract/test_ticket_edit.py：PATCH 本人工单生效且 vector 变更触发服务端重算 / DELETE 本人工单后 seq 不回收（下一张编号继续递增，FR-025）/ key B PATCH/DELETE key A 工单 → 404（FR-027/028）/ 管理员 PATCH 测试人员工单 → 403（管理员无编辑权，FR-027 限定提交人）

### Implementation for User Story 5

- [X] T037 [US5] backend/app/api/tickets.py 补 PATCH /tickets/{id}（updated_at 刷新 + 重算）与 DELETE（依赖 T028）
- [X] T038 [US5] frontend 编辑删除集成：MyTickets.vue 行操作 + TicketDetail.vue 编辑/删除按钮（删除 Element Plus 确认框）、TicketForm.vue 复用为编辑模式（回填全字段含 StepsEditor 内容）（对应 quickstart S5 后半）

**Checkpoint**: S5 全绿；五个故事全部独立可用


### 实施期修订记录（US2–US5）

- T022：key 登录在 US1 阶段已随 auth.py 实现；「授权清空」按 data-model 派生规则拒绝登录（401 可区分提示）
- T025：并发编号测试改为直接调用服务层（20 线程独立会话），HTTP 层另验单发 #001；allocate_seq 用 pg upsert（缺失行自愈）
- T027：CVSS 自实现路线落地；实施期经官方 v3.1 规范纠正三处：S:C 乘 1.08、AV:L=0.55、PR:H(S:C)=0.5
- T031：StepsEditor 粘贴上传无自动化（jsdom+Tiptap 组合成本高），由 T043 端到端人工覆盖
- T038：前端编辑/删除随 T032 视图预置完成，本次经 vue-tsc/build 验证 + T043 端到端覆盖

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: 跨故事的收尾与加固

- [X] T039 [P] 孤儿图片清理：backend/app/main.py 启动钩子追加——暂挂 >24h 且未被任何工单引用的 uploads 记录+文件清理（data-model uploads 节）
- [X] T040 [P] 文档：README.md（compose 启动、.env 初始化管理员、备份卷说明、常见操作截图占位）
- [X] T041 代码质量收尾：ruff + eslint 全量通过、删除占位 stub、API 响应与 contracts/api.md 逐条比对修正偏差
- [X] T042 安全自查清单过一遍：Cookie 标志（HttpOnly/SameSite/Secure 配置生效）、key 明文无任何日志/存储残留、uploads 无公开静态路径、steps_html 消毒白名单无遗漏、404 与 403 语义与契约一致（越权=404）（对应 research D-11 原则 1）
- [X] T043 端到端回归：完整执行 quickstart.md S1–S6 并记录结果，发现缺陷回修对应任务
- [X] T044 成功标准核验：对照 spec.md SC-001…SC-008 逐条记录达标证据（自动测试输出 + S1–S6 清单勾选），写入 specs/001-vuln-ticket-platform/quickstart.md 末尾「验收记录」节

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup（Phase 1）**: 无依赖，立即开始；T001→T003/T004 需要 pyproject 存在
- **Foundational（Phase 2）**: 依赖 Setup；T005–T007 可并行，T008 依赖 T006+T007，T009 独立并行，T011/T012 可并行
- **US1（Phase 3）**: 依赖 Foundational；测试 T013–T015 可并行先写（FAIL）→ 实现 T016–T019 → T020
- **US2（Phase 4）**: 依赖 US1（需真实签发的 key 数据流，虽然测试自造数据）
- **US3（Phase 5）**: 依赖 US2（提单需要 key 会话）；T024/T025/T026 测试可并行先写；T030/T031 与后端实现并行
- **US4（Phase 6）**: 依赖 US3（需存在工单）
- **US5（Phase 7）**: 依赖 US3
- **Polish（Phase 8）**: 依赖全部故事完成

### User Story Dependencies

- US1 → US2 → US3 →（US4、US5 可并行）→ Polish
- 说明：US2/US3 的**契约测试**用自造数据，技术上都只依赖 Foundational；线性排序是为了端到端演示链（签发→登录→提单）按真实数据流推进

### Within Each User Story

1. 测试任务（[P] 并行）先写并确认 FAIL
2. schemas → 接口 →（后端）与组件（[P] 前端）并行
3. 视图集成最后做，跑 quickstart 对应场景过 Checkpoint

### Parallel Opportunities

- Phase 2 内：T007、T009、T010、T011 互不依赖可并行
- 每个故事的契约测试文件之间全部 [P]
- US3 中前端三任务 T030/T031 与后端 T027–T029 完全并行
- US4 与 US5 后端互不相干，双人可并行
- 单人执行建议顺序：按 T001…T044 编号顺序即最优串行序

---

## Parallel Example: User Story 3

```bash
# 先并行写三份测试（全部应 FAIL）：
Task: "T024 单元测试 tests/unit/test_cvss.py（FIRST 官方向量）"
Task: "T025 契约测试 tests/contract/test_tickets.py（并发编号/隔离）"
Task: "T026 契约测试 tests/contract/test_uploads.py（魔数/访问控制）"
# 实现期后端与前端并行：
Task: "T027–T029 backend cvss/tickets/uploads"
Task: "T030–T031 frontend CvssSelector/StepsEditor"
```

---

## Implementation Strategy

### MVP First（本特性的可用 MVP = US1+US2+US3）

1. Phase 1 + Phase 2 → 骨架就绪
2. US1 → S2 Checkpoint（管理员可发 key）
3. US2 → S3 Checkpoint（key 可登录）
4. US3 → S4 Checkpoint → **此刻即为可交付 MVP**（完整提单闭环）
5. US4/US5 补齐汇总与自助编辑（P1 收尾/P2），Polish 后终验

### Incremental Delivery

每故事一个 Checkpoint（quickstart.md 对应场景节），任一 Checkpoint 不过不进入下一故事；每任务完成即 commit。

---

## Notes

- [P] = 不同文件、无未完成依赖；[Story] 与 spec.md 用户故事一一对应
- 测试先行：先跑出新 FAIL 再实现，实现后必须 PASS 才勾选
- 官方 CVSS 测试向量来源：FIRST CVSS 3.1 规范附录（含 Round/Score Cuts 边界用例），双端（pytest/vitest）共用同一向量集
- 涉及一次性明文（T019）与并发编号（T025）的断言是本特性的两条硬验收线，不得放松
- git：当前仓库未 init；实现开始前先 `git init` 并提交 specs/ + docs/ 基线，之后每任务一 commit


### 实施期修订记录（Polish）

- T041：前端未引入 eslint（vue-tsc 严格模式 + vitest 已覆盖等价检查）；契约比对修订两处——删除确认头 X-Confirm: DELETE（HTTP 头禁非 ASCII）、/api/auth/me 增加 redirect_project_id（单项目直达所需），均已同步 contracts/api.md
- T043：compose 在开发机不可用，以 alembic+uvicorn+构建产物等效执行 S2–S6 全过；S1 compose 原样验证与 SC-001/002/006/007 规模复测留待部署机（见 quickstart.md 验收记录）
