# Research & Decisions: 提单 meta 区块与项目级模板管理

日期：2026-12-18 ｜ 特性：002-ticket-meta-templates ｜ 下游：data-model.md / contracts/api.md

本特性为存量系统增量开发，技术栈无新增选型（FastAPI + SQLAlchemy + Alembic + PostgreSQL + Vue 3 + Element Plus 全部沿用 001）。研究聚焦**数据建模、权限语义、key 生命周期与模板的交互**四个设计点。

## D-1 meta 以独立列存储，不用 JSON

**Decision**：`tickets` 表新增 5 个独立列（`meta_source` / `meta_type` / `meta_product` / `meta_version` / `meta_product_ssg`），模板表同构 5 列。

**Rationale**：字段固定且语义明确（spec FR-001 五项列死）；独立列类型可控、长度可控，未来报告导出/列表展示直接可用；与仓库现有显式列风格（tickets 全部平铺列）一致。JSON 列会引入 schema-free 漂移，校验只能上移到应用层，收益为零。

**Alternatives considered**：
- 单 JSONB 列 `meta`——省列数但失去列级约束，且 001 无任何 JSON 先例，否决。

## D-2 枚举存稳定码 + 中文标签映射（沿用 severity 惯例）

**Decision**：`meta_type` 存 `pentest`（渗透测试）/ `assessment`（安全评估）；`meta_source` 存 `independent`（独立测评）。中文文案经标签映射输出，不直接存中文。

**Rationale**：与 `severity`（low/medium/high/critical + SEVERITY_LABELS_ZH）同一惯例；码稳定，界面文案可调，未来扩展枚举只加常量。工单存的是**提交时刻的码**，即值快照——模板/枚举后续变化不影响已提交工单（FR-006）。

## D-3 「严格原样」的服务端口径

**Decision**：服务端对三个自由输入字段**不做任何 strip/大小写转换/规范化**，原字节入库原样返回；必填校验用 `value.strip() == ""` 判空（校验逻辑不改写存储值）；超长拒绝并明确提示，绝不静默截断。

**Rationale**：FR-004 与 SC-003 要求逐字符一致（含首尾空格、大小写、不可见字符）；静默截断/修剪都违反原样语义。判空用 strip 只影响「是否放行」，不影响「存什么」。前端同样不 trim 即发送。

**Length caps**：`meta_product` varchar(300)、`meta_version` varchar(300)、`meta_product_ssg` varchar(200)。示例值（`ZXEDM iEMS`、`ElasticNet_UME_R32_V16.26.32.05`、`万建民10336477`）远低于上限。

## D-4 存量工单兼容：DB 列可空、应用层必填

**Decision**：迁移新增的 5 列在 DB 层 nullable（存量工单为 NULL）；新建/编辑工单时应用层强制五项必填（FR-005），API 对缺失项返回 400 逐字段提示。

**Rationale**：无合理默认值可回填存量（产品名称/版本是事实数据，编造默认违反原样原则）；`TicketOut.meta` 对存量工单返回 `null`，详情页显示「未填写」。DB 层 NOT NULL + server_default 不可行（没有合理默认）。

## D-5 模板属主建模：双可空 FK + CHECK 约束

**Decision**：`templates.owner_admin_id` 与 `templates.owner_key_id` 二者恰好其一非空（DB CHECK 约束兜底），分别表示管理员项目级模板与测试人员个人模板。

**Rationale**：属主是两种不同实体（admin_users / api_keys），多态单列（type+uuid）会失去外键完整性，且仓库无多态先例。双 FK + CHECK 保持引用完整、可 JOIN 出 display_name，与 001 的 sessions 表（admin_id/key_id 二选一可空）同构——**仓库已有同款先例**，风格一致。

**Alternatives considered**：多态 owner_type 列——丢外键约束，否决。

## D-6 共享模型：`is_shared` 布尔列，可见性派生不落库

**Decision**：`templates.is_shared boolean default false`，仅对 key 属主模板有意义。可见范围是派生规则（读取时计算），不另建授权表：

| 模板种类 | 判定 | 谁可用 | 谁可见（管理页） | 谁编辑 | 谁删除 |
|---|---|---|---|---|---|
| 管理员项目级 | `owner_admin_id IS NOT NULL` | 项目全部测试人员 + 管理员 | 同左 | 仅该管理员 | 该管理员 + 任意管理员 |
| 个人·未共享 | `owner_key_id = 本人` | 仅属主 | 仅属主 | 属主 | 属主 |
| 个人·已共享 | `owner_key_id != 本人 && is_shared` | 项目全部测试人员 | 项目全部测试人员 + 管理员 | 仅属主 | 属主 + 任意管理员 |

**Rationale**：FR-012 裁定「测试人员仅可见可用范围」，可见集 = 可用集，一张派生规则即可表达，无需 share 授权明细表（YAGNI——共享粒度是「对全项目」，不是「对指定人」）。管理员可见已共享模板便于治理（删除权见 FR-014），但他人**未共享**私有模板对管理员也不可见（属隐私边界，spec 未要求管理员查看，Default 拒绝）。

## D-7 key 失效的模板清理：事件级联 + 读取时过滤，无定时任务

**Decision**：
1. **吊销**（`POST /admin/keys/{id}/revoke`）与**删除记录**（`DELETE /admin/keys/{id}`）两个管理端点内联级联：物理删除该 key 名下全部模板（含共享中的）。
2. **自然过期**（时间派生态，无事件）：模板列表/套用查询一律叠加过滤「属主 key 仍可用（active 且未过期且未删）」，过期 key 的模板对所有人即时不可见；物理行延后到管理员吊销/删记录时清除。

**Rationale**：FR-016 裁定「随 key 删除」。过期是派生态（001 即如此设计，无 cron），读时过滤保证**可观测行为**与规格一致（下次进入模板即消失）；物理清理挂在已有的两个管理动作上，不引入后台任务（延续 001「组件越少越好」的部署原则）。已提交工单的 meta 快照是 tickets 自己的列，与模板无引用关系，天然不受影响（FR-006）。

**Alternatives considered**：读时顺带物理删除过期属主模板——写放大且把清理成本摊到每次读取；过滤+事件级联已满足可观测语义，否决。

## D-8 API 形状：工单 meta 为嵌套对象；套用是纯前端行为

**Decision**：
- `TicketIn` / `TicketOut` 增加嵌套 `meta` 对象（`{source, type, product, version, product_ssg}`），存量工单 `meta=null`。嵌套而非平铺五字段：语义聚合、与界面「meta 区块」对应、后续字段扩展不动顶层结构。
- 模板端点：
  - `GET /api/projects/{pid}/templates` —— 当前身份可用集（管理员=项目全部；key=可用范围）
  - `POST /api/projects/{pid}/templates` —— 创建（管理员→项目级；key→个人，可带 `shared=true`）
  - `PATCH /api/templates/{id}` —— 属主改名称/字段/共享开关
  - `DELETE /api/templates/{id}` —— 属主或任意管理员
  - 越权/跨项目/不存在一律 404（沿用工单「不泄露存在性」惯例，contracts §4）
- **「套用模板」不设端点**：前端从列表取值填充表单即可，无服务端状态变化；「另存为模板」= POST。

**Rationale**：套用本质是客户端表单填充，服务端无状态可改；为它造端点是伪需求。

## D-9 前端结构：MetaFields 复用组件 + 双角色复用同一模板管理页

**Decision**：
- 新组件 `MetaFields.vue`：五字段表单（来源只读、类型单选、三项原样输入），提单/编辑页与模板管理弹窗共用，保证填写体验与校验一致。
- 提单页 `TicketForm.vue`：meta 区块（MetaFields）+ 顶部「套用模板」选择器 + 「另存为模板」按钮；编辑工单时隐藏模板操作（meta 已有值，直接改）。
- 新页面 `Templates.vue` 挂 `/projects/:projectId/templates`，**管理员与测试人员同一页面**，能力按身份与属主动态显隐（权限矩阵见 D-6）；管理员从 `ProjectDetail.vue` 加入口链接，测试人员从 `MyTickets.vue` 头部加入口。
- 编辑已有工单时若 `meta=null`（存量单），区块显示「未填写」并允许补填保存。

**Rationale**：双角色复用一个页面避免两套几乎相同的 UI；能力显隐由前端按 `is_mine`/角色判定，服务端仍权威校验（前端只是展示层）。

## D-10 测试策略

**Decision**：后端契约测试为主（pytest + httpx，沿用 001 布局）：
- meta 必填逐字段 400；原样保留（含首尾空格/大小写/中文混排断言）；CVSS 富文本字段与 meta 互不干扰
- 模板权限矩阵全组合（admin×project、key×own、key×shared、key×private-他人 → 404/403 边界）
- 快照不变性：改/删/取消共享模板后已提交工单 meta 逐字符不变
- key 吊销/删记录级联删模板；过期 key 模板从列表消失
- 前端 Vitest：MetaFields 校验与原样提交（不 trim 断言）

## D-11 部署与迁移

单 alembic revision：加 5 列（tickets，nullable）+ 建 templates 表（含 CHECK）。无新容器、无新依赖、无配置项；Docker Compose 结构不变。
