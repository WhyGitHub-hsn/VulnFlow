# Data Model: 提单 meta 区块与项目级模板管理

日期：2026-12-18 ｜ 特性：002-ticket-meta-templates ｜ 前置：research.md ｜ 基线：001 data-model.md

沿用 001 约定：UUID 主键、UTC 时间戳、枚举存稳定码 + 中文标签映射。本特性只新增「tickets 5 个 meta 列」与「templates 表」，其余实体不动。

## 实体总览（增量部分）

```text
tickets      + meta_source/meta_type/meta_product/meta_version/meta_product_ssg（值快照，与模板零引用）
projects     1 ─── n templates
admin_users  1 ─── n templates（owner_admin_id；项目级模板）
api_keys     1 ─── n templates（owner_key_id；个人模板，可 is_shared）
templates    owner 二选一：CHECK 恰好一列非空（同 sessions 表先例）
```

**关键解耦**：工单 meta 是提交时刻的值快照，与模板**没有任何外键/引用关系**——模板改、删、共享状态变化、属主 key 失效均不影响已提交工单（FR-006/007）。

## tickets 增量列

| 字段 | 类型 | 约束/规则 |
|------|------|----------|
| meta_source | varchar(20) | DB 可空（兼容存量）；应用层必填；固定码 `independent`（独立测评，本期唯一合法值） |
| meta_type | varchar(20) | 同上；码 `pentest`（渗透测试）/ `assessment`（安全评估），二选一 |
| meta_product | varchar(300) | 同上；**逐字符原样**，服务端不 trim/不转大小写/不截断（D-3） |
| meta_version | varchar(300) | 同上；发现研发版本，如 `ElasticNet_UME_R32_V16.26.32.05` |
| meta_product_ssg | varchar(200) | 同上；产品SSG，如 `万建民10336477` |

- **校验口径**（服务端权威，FR-005）：码字段必须 ∈ 合法集；三个自由字段 `value.strip() != ""` 才放行（判空不改写存储值），超长 422 拒绝并逐字段提示，绝不静默截断。
- **存量工单**：五列 NULL → `TicketOut.meta = null`，详情页显示「未填写」；编辑存量单时允许补填保存（补填后与其他单同规则）。
- **标签映射**（展示用，随码入库不随码变化）：沿用 `SEVERITY_LABELS_ZH` 惯例新增 `META_SOURCE_LABELS_ZH` / `META_TYPE_LABELS_ZH`。

## templates（模板）

| 字段 | 类型 | 约束/规则 |
|------|------|----------|
| id | UUID | PK |
| project_id | UUID FK→projects | 非空；模板作用域限定本项目（FR-017），跨项目不可见不可用 |
| name | varchar(100) | 非空；允许重名（FR-015），列表以「类型+创建者」辅助区分 |
| owner_admin_id | UUID FK→admin_users，可空 | 项目级模板属主 |
| owner_key_id | UUID FK→api_keys，可空 | 个人模板属主；**CHECK：二者恰好其一非空** |
| is_shared | boolean | 默认 false；仅 owner_key_id 模板有意义（管理员项目级模板天然全员可用，忽略此列） |
| meta_source / meta_type / meta_product / meta_version / meta_product_ssg | 同 tickets meta 列 | DB 可空列不建（模板创建走同一服务端校验，实际恒非空）；原样规则同 D-3 |
| created_at / updated_at | timestamptz | updated_at 随编辑刷新 |

- **软删/硬删**：物理删除（FR-014；无回收站需求）。删除不影响任何工单（零引用）。
- **project 归档/软删效应**：项目非 active 时模板仍在库，但模板端点按「项目不可进入即 403/404」闸门拒绝访问（与工单一致）；项目软删（deleted）后模板数据随库保留、所有入口消失，不做级联清理（与 001 项目软删语义一致）。

## 权限与派生规则汇总

**属主二态**（CHECK 兜底）：`owner_admin_id IS NOT NULL XOR owner_key_id IS NOT NULL`

**模板可见性/可用性/操作权矩阵**（research D-6，对齐 FR-012/013/014）：

| 身份 × 模板 | 可见（管理页） | 可用（套用） | 编辑（名称/字段/共享开关） | 删除 |
|---|---|---|---|---|
| 管理员 × 自己的项目级模板 | ✓ | ✓ | ✓ | ✓ |
| 管理员 × 他人的项目级模板 | ✓ | ✓ | ✗（404，同工单不泄露存在性口径→此处 403/404 见契约） | ✓（治理权） |
| 管理员 × 测试人员已共享模板 | ✓ | ✓ | ✗ | ✓ |
| 管理员 × 测试人员未共享私有模板 | ✗ | ✗ | ✗ | ✗（不可见即不可删） |
| key × 自己创建的模板 | ✓ | ✓ | ✓（含共享开关） | ✓ |
| key × 项目级模板 | ✓ | ✓ | ✗ | ✗ |
| key × 他人已共享模板 | ✓ | ✓ | ✗ | ✗ |
| key × 他人未共享私有模板 | ✗ | ✗ | ✗ | ✗ |

**可用模板集**（key 视角，`GET /projects/{pid}/templates` 的过滤式）：

```text
usable = (owner_admin_id IS NOT NULL)
      OR (owner_key_id = 本人)
      OR (is_shared = true)
且 project 可进入（grant 行存在 && project.status = active）
且 属主 key 仍可用（owner_key_id 为 NULL 或该 key: status=active && now < expires_at && deleted_at IS NULL）—— D-7 读时过滤
```

管理员视角：项目内全部模板（不含他人未共享私有模板，见矩阵）。

**key 失效清理**（D-7，FR-016）：

| 事件 | 动作 |
|---|---|
| 管理员吊销 key（revoke） | 内联级联：物理删除该 key 全部模板（含共享中的），与吊销同事务 |
| 管理员删除 key 记录（delete） | 同上（此时 key 必已吊销/过期） |
| key 自然过期（时间派生态，无事件） | 读时过滤使其模板对所有入口即时消失；物理行待管理员吊销/删记录时清除 |

**工单与模板的解耦规则**：修改/删除/取消共享模板、属主 key 吊销过期 → 已提交工单 meta 逐字符不变（tickets 自持列）。

**key 的操作授权级别**（OP_VIEW 仅浏览 key）：模板端点仅要求「可进入项目」（key_can_access_project），不叠加 OP_EDIT_DELETE 要求——仅浏览 key 不能提单，套用/建模板对其无意义但也无害（YAGNI，不加闸门；提单入口本身已被 canEdit 拦截）。
