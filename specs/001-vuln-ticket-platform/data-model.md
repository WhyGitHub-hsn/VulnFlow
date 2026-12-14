# Data Model: 漏洞提单平台（VulnFlow）

日期：2026-12-14 ｜ 特性：001-vuln-ticket-platform ｜ 前置：research.md

所有主键使用 UUID；时间戳一律 UTC 存储、界面按本地时区展示；金额类字段无。

## 实体总览

```text
admin_users 1 ─── n sessions（管理员会话）
api_keys    1 ─── n sessions（key 会话）
api_keys    n ─── n projects   （经 key_project_grants）
projects    1 ─── n tickets    1 ─── n uploads（复现步骤内嵌图片）
api_keys    1 ─── n tickets（提交人）
project_counters 1 ─── 1 projects（工单序号）
```

## 实体定义

### admin_users（管理员）

| 字段 | 类型 | 约束/规则 |
|------|------|----------|
| id | UUID | PK |
| username | varchar(64) | 唯一，非空；登录名 |
| password_hash | varchar(255) | argon2id 摘要，非空 |
| is_active | boolean | 默认 true；停用后既有会话即时失效 |
| created_at | timestamptz | 非空 |

- 多账号权限完全相同（无角色列）；首个账号由应用启动逻辑用环境变量初始化（仅当表为空时）。

### projects（项目）

| 字段 | 类型 | 约束/规则 |
|------|------|----------|
| id | UUID | PK |
| name | varchar(200) | 非空；界面列表按创建时间倒序 |
| remark | text | 可空 |
| status | enum | `active` / `archived` / `deleted`，默认 `active` |
| created_at / archived_at / deleted_at | timestamptz | 归档与软删时间 |

- **状态机**：`active → archived`（管理员归档，可逆）→ `active`；`active|archived → deleted`（软删，二次确认，不可逆于界面）。
- **授权效应**：仅 `status=active` 时 key 才能进入/提单；`archived/deleted` 下既有授权条目保留但访问被拒；工单数据保留，管理员仍可只读查看 `archived` 项目的工单，`deleted` 项目从所有列表消失。

### api_keys（临时 key = 测试人员身份）

| 字段 | 类型 | 约束/规则 |
|------|------|----------|
| id | UUID | PK |
| display_name | varchar(100) | 非空；管理员标注的姓名，用于所有工单展示 |
| key_hash | char(64) | SHA-256 hex，唯一索引；明文 `vf_<32位base62>` 永不入库 |
| issued_by | UUID FK→admin_users | 非空 |
| expires_at | timestamptz | 非空；默认创建 +7 天，创建时自定义 |
| status | enum | `active` / `revoked`，默认 `active` |
| created_at / revoked_at | timestamptz | — |

- **派生态（不入库，读取时计算）**：`expired = (now > expires_at)`；`usable = status=active && !expired`。
- **状态机**：`active → revoked`（不可逆）；`expired` 是 `active` 上的时间派生。
- **明文找回**：不支持。丢失即吊销重签（research D-10）。

### key_project_grants（授权关系）

| 字段 | 类型 | 约束/规则 |
|------|------|----------|
| id | UUID | PK |
| key_id | UUID FK→api_keys | 与 project_id 组合唯一 |
| project_id | UUID FK→projects | — |
| granted_by | UUID FK→admin_users | 非空 |
| granted_at | timestamptz | 非空 |

- 增授权 = 插入行；移除授权 = 删行（不保留历史，需求未要求）。
- 项目归档不改授权行，访问判定由 projects.status 闸门承担（见上）。
- **有效授权**判定 = 行存在 && project.status=active && key.usable。

### sessions（服务端会话）

| 字段 | 类型 | 约束/规则 |
|------|------|----------|
| id | UUID | PK |
| token_hash | char(64) | SHA-256 hex，唯一索引；Cookie 只携带随机 token 原文 |
| principal_type | enum | `admin` / `key` |
| admin_id | UUID FK，可空 | principal=admin 时非空 |
| key_id | UUID FK，可空 | principal=key 时非空 |
| created_at | timestamptz | — |
| expires_at | timestamptz，可空 | admin：创建+12h；key：NULL（随 key 实时判定） |
| revoked_at | timestamptz，可空 | 登出或主动吊销时写入 |

- **会话有效** = `revoked_at IS NULL && (admin: now<expires_at; key: key.usable)`；key 会话另在访问项目级资源时叠加 grants 判定。
- Cookie：`HttpOnly; SameSite=Lax; Path=/`（`Secure` 由配置开关，内网 http 默认关）。

### tickets（工单）

| 字段 | 类型 | 约束/规则 |
|------|------|----------|
| id | UUID | PK |
| project_id | UUID FK→projects | 与 seq 组合唯一 |
| seq | integer | 项目内自增编号，展示为 `#001`（补零 3 位） |
| created_by_key_id | UUID FK→api_keys | 非空；提交人；**即使 key 后被吊销仍保留**（工单不随 key 删除） |
| target | varchar(500) | 被测目标，可空、自由文本 |
| title | varchar(300) | **必填** |
| cvss_vector | varchar(100) | **必填**；如 `CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H`；入库前服务端解析校验 |
| cvss_score | numeric(3,1) | 服务端计算，0.0–10.0，客户端值一律忽略 |
| severity | enum | `low`/`medium`/`high`/`critical`，服务端按分数映射 |
| description | text | 可空 |
| location | varchar(1000) | 可空 |
| payload | text | 可空；等宽原样存储展示 |
| steps_html | text | 可空；消毒后的白名单 HTML（Tiptap 产物），内嵌 `<img data-upload-id="…">` |
| created_at / updated_at | timestamptz | updated_at 随编辑刷新 |

- **验证规则**：title、cvss_vector 必填（FR-024）；vector 必须可解析且含完整 8 个度量项；score/severity 由后端重算并覆盖（FR-021/022）。
- **无状态流转**：创建后没有审核/修复状态；仅可被提交人编辑或删除（FR-027）。
- **删除**：物理删除行（需求未要求回收站）；`seq` 不回收（计数器只增不减）。

### uploads（图片资产）

| 字段 | 类型 | 约束/规则 |
|------|------|----------|
| id | UUID | PK；即 URL 中的标识 |
| stored_name | varchar(80) | 卷内随机文件名（UUID + 白名单扩展名） |
| original_name | varchar(255) | 展示用原始文件名 |
| mime | varchar(50) | 魔数校验后的实际类型 |
| size_bytes | integer | ≤ 5×1024×1024 |
| sha256 | char(64) | 完整性/去重统计用 |
| ticket_id | UUID FK，可空 | 上传时为 NULL（暂挂），工单保存时按 steps_html 引用回填 |
| uploaded_by_key_id | UUID FK→api_keys | 非空 |
| created_at | timestamptz | — |

- **读取授权**（`GET /api/uploads/{id}`）：管理员全量；key 会话仅当 `uploaded_by_key_id = 本人` 或 `ticket_id ∈ 本人工单`。默认拒绝。
- **孤儿清理**：暂挂超过 24h 且未被任何工单引用的记录由启动任务顺带清理（可选项，不阻塞验收）。

### project_counters（工单序号）

| 字段 | 类型 | 约束/规则 |
|------|------|----------|
| project_id | UUID PK FK→projects | 创建项目时同步建行，next_seq=1 |
| next_seq | bigint | 下一个可用编号 |

- **分配算法**（与工单插入同事务）：`UPDATE project_counters SET next_seq = next_seq + 1 WHERE project_id = :pid RETURNING next_seq - 1`；行锁串行化保证并发不重号、不跳号、删除不回收（research D-09）。

## 派生规则汇总

| 规则 | 定义 |
|------|------|
| key 可登录 | `status=active && now ≤ expires_at` |
| key 可进入项目 P | 可登录 && grant(key,P) 存在 && `P.status=active` |
| 测试人员可见工单 | `ticket.created_by_key_id = 本人 key` && 可进入该项目 |
| 管理员可见工单 | 项目未软删（archived 可只读） |
| 风险等级 | 0.0–3.9 低 / 4.0–6.9 中 / 7.0–8.9 高 / 9.0–10.0 严重（服务端映射） |
| 提交人姓名 | `api_keys.display_name`（按创建时的 key 关联，不冗余存储） |
