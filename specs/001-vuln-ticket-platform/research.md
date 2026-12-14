# Research: 漏洞提单平台（VulnFlow）

日期：2026-12-14 ｜ 特性：001-vuln-ticket-platform ｜ 输入：spec.md + docs/REQUIREMENTS.md

> 说明：本次规划期间 Context7 文档服务不可用，库版本未在线核验；研究结论只锁定**大版本与技术路线**，小版本在实现期以官方文档为准。

## D-01 后端框架：FastAPI（Python 3.12）

- **Decision**: FastAPI + uvicorn，单体应用
- **Rationale**: 用户既定提议；Pydantic v2 做请求校验贴合表单型业务；自动生成 OpenAPI 文档可直接充当契约核对物；团队维护心智负担低
- **Alternatives considered**: Go（Gin/Echo，单二进制更省资源，但开发迭代速度与本团队提议不符）；NestJS（前后端同语言，但类型安全与校验生态不如 Pydantic 严谨）；Django（自带 admin 与本次自定义授权模型冲突，框架过重）

## D-02 ORM 与迁移：SQLAlchemy 2.0 + Alembic

- **Decision**: SQLAlchemy 2.0（声明式映射）+ Alembic 管理结构迁移
- **Rationale**: 工单/授权关系是典型关系模型；Alembic 迁移保证「重建容器不丢数据」的升级路径
- **Alternatives considered**: 原生 SQL + 手写迁移（可控但费工）；Tortoise ORM（异步但生态小于 SQLAlchemy）

## D-03 数据库：PostgreSQL 16+

- **Decision**: PostgreSQL，独立容器，数据落 compose 卷 `pgdata`
- **Rationale**: 用户既定提议；事务 + 行锁（`SELECT … FOR UPDATE`）是并发工单编号连续性的最简保障；enum/约束/唯一索引齐全
- **Alternatives considered**: SQLite（零运维，但 50 并发写与行锁语义不如 PG 明确，且用户已提议 PG）；MySQL（无优势）

## D-04 前端：Vue 3 + TypeScript + Vite + Element Plus + Pinia

- **Decision**: Vue 3 SPA，Element Plus 组件库，Pinia 状态，Vue Router 路由守卫
- **Rationale**: 用户既定提议；Element Plus 的中文表单/表格/消息组件覆盖管理员端全部交互；Vite 构建产物由后端静态托管
- **Alternatives considered**: React + Ant Design（能力等价，非用户提议）；Naive UI（组件覆盖略窄）

## D-05 图文混排编辑器：Tiptap

- **Decision**: 复现步骤用 Tiptap（Vue 3 原生）；粘贴图片/点击上传统一走 `POST /api/projects/{id}/uploads`，编辑器内插入 `<img data-upload-id>`
- **Rationale**: 模块化、Vue 3 集成成熟、粘贴事件可拦截并上传；产物 HTML 便于服务端白名单消毒
- **Alternatives considered**: WangEditor v5（中文文档好，但社区维护节奏慢于 Tiptap）；Quill（Vue 3 集成需额外封装）

## D-06 CVSS 3.1 计算：服务端权威计算 + 双端一致校验

- **Decision**:
  - 后端 `core/cvss.py`：解析向量串 → 按 CVSS 3.1 官方公式计算分数 → 映射等级；**提交时以后端计算为准**，前端显示值仅作实时反馈
  - 优先选用成熟的开源 CVSS 3.1 计算库；若实现期核查其维护状态不佳，则按 FIRST 官方规范自实现——两种路线都必须以 FIRST 官方发布的测试向量（含 Score Cuts 与 Round 相关的边界用例）做单元测试
  - 前端 CvssSelector 用同一组官方向量做 Vitest 断言，保证双端一致
- **Rationale**: 分数与等级是安全数据，绝不能信任客户端计算；官方向量是唯一可靠的正确性基准
- **Alternatives considered**: 仅前端算分直接入库（违反 FR-021 精神，拒绝）

## D-07 认证与会话：DB 会话表 + HttpOnly Cookie

- **Decision**:
  - 两种主体共用一套会话机制：`sessions` 表存服务端会话（token 只存 SHA-256 摘要），浏览器持 `HttpOnly; SameSite=Lax` Cookie
  - 管理员：账号密码（argon2id 慢哈希），会话固定时长（默认 12h）
  - 测试人员：key 即身份；**每次请求实时校验** `key 状态=有效 && 未过期 && 所访问项目在授权内`，因此吊销/过期/移除授权下一跳请求即生效（FR-017）
  - key 值格式：`vf_` + 32 位随机（密码学随机源、base62）；明文仅创建响应返回一次，库中存 SHA-256 摘要。key 属高熵凭证（不同于人选口令），用快速哈希 SHA-256 是业界通行做法（API token 同理）；管理员口令才需要慢哈希
- **Rationale**: JWT 无状态的代价是无法即时吊销，与 FR-017 直接冲突；50 并发下单次 DB 会话查询开销可忽略
- **Alternatives considered**: JWT + 黑名单（复杂度更高仍要查库）；签名 Cookie（吊销同样需要服务端状态，等于绕回会话表）

## D-08 上传图片：卷目录存储 + 鉴权读取

- **Decision**: 文件以随机 UUID 存 compose 卷 `uploads/`，`uploads` 表记元数据（原始名、MIME、大小、SHA-256、所属工单、上传者）；读取一律走 `GET /api/uploads/{id}` 鉴权接口，**不开放静态目录**
- **访问规则**: 管理员全量可读；测试人员仅可读「自己上传的」与「自己工单内嵌的」图片
- **校验**: 大小 ≤5MB；MIME 白名单 png/jpeg/webp/gif（校验魔数而非仅扩展名）；工单保存时对复现步骤 HTML 做白名单消毒（保留 p/ul/ol/li/strong/em/code/pre/img/br/h1–h3，`img` 仅接受 `data-upload-id`）
- **Rationale**: 渗透证据截图敏感，公网可猜的静态路径不可接受（即使内网，隔离原则同样适用）
- **Alternatives considered**: 对象存储 MinIO（第三容器，规模不需要）；数据库 bytea 存图（备份膨胀）

## D-09 工单编号：计数器表 + 行锁

- **Decision**: `project_counters(project_id PK, next_seq)`；创建工单事务内 `UPDATE project_counters SET next_seq = next_seq + 1 WHERE project_id = ? RETURNING next_seq`（行锁串行化），所得值即工单 `seq`；`(project_id, seq)` 唯一约束兜底
- **Rationale**: 天然满足「连续、不跳号、删除不复用、并发无冲突」；实现仅 3 行 SQL
- **Alternatives considered**: `max(seq)+1` + 唯一约束重试（并发下需重试循环）；数据库 sequence（不保证与项目绑定的连续可读性）

## D-10 登录链接与 key 传递

- **Decision**: 签发成功页展示 `http://<host>/login?key=<明文>` 一键链接 + 明文 key 本身；明文**仅该次响应**存在，关闭后不可找回，只能吊销重签
- **风险与缓解**: key 出现在 URL query 可能进浏览器历史/代理日志 → 平台定位内网部署、key 短有效期（默认 7 天）、可随时吊销，风险可接受；后续可选升级为 URL fragment（`#key=`）规避服务端日志，实现期不做（YAGNI）
- **Alternatives considered**: 二维码扫码（桌面场景收益低，列为后续可选项）

## D-11 最小宪法建议集（待 /speckit-constitution 批准）

供用户确认的项目原则（本特性已自律遵循）：

1. **安全默认**：凭证只存哈希、上传不公开路径、越权按「默认拒绝」实现并纳入契约测试
2. **简单优先（YAGNI）**：不做当前需求之外的功能层（无缓存/队列/微服务）；每个组件的存在必须能在需求文档中指出对应条款
3. **关键路径测试优先**：鉴权、隔离、CVSS 算分、并发编号四类路径必须有自动化测试；官方向量/官方规范是算分唯一基准
4. **一键部署**：`docker compose up` 后系统可用，升级靠迁移不靠手工改库
5. **中文界面**：面向用户的文案一律中文，错误信息可指导下一步动作

## 遗留 NEEDS CLARIFICATION

无（spec 阶段已全部收敛为 Assumptions / 决策）。
