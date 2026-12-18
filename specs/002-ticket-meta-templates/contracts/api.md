# API Contract: 提单 meta 区块与项目级模板管理

日期：2026-12-18 ｜ 特性：002-ticket-meta-templates ｜ 基线：001 contracts/api.md（认证/通用语义全部沿用，本文档只写增量）

## 通用语义（增量）

- 鉴权：同 001——Cookie 会话；`admin` 身份与 `key` 身份分别标注在各端点
- 会话对象 `Meta`（工单与模板共用，**三个自由字段服务端零改写，原样存储原样返回**）：

```jsonc
{
  "source": "independent",        // 固定 independent（独立测评）；本期唯一合法值
  "type": "pentest",              // pentest=渗透测试 | assessment=安全评估
  "product": "ZXEDM iEMS",        // 原样；1..300 字符（strip 后非空，存储不 strip）
  "version": "ElasticNet_UME_R32_V16.26.32.05",  // 原样；1..300
  "product_ssg": "万建民10336477"  // 原样；1..200
}
```

- meta 校验失败：缺对象/码非法/自由字段空白 → **400**，`detail` 逐字段中文提示，如 `"meta.product 不能为空"`；超长 → **422**（与既有 Pydantic 长度约束行为一致），均不静默截断
- 存量工单（001 期创建）：`meta` 字段为 `null`

## 1. 工单 meta 扩展

### POST /api/projects/{project_id}/tickets ／ PATCH /api/tickets/{ticket_id}

请求体在 001 基础上**新增必填成员 `meta`**（Meta 对象，五成员全必填，FR-005）：

```jsonc
// TicketIn（增量部分）
{
  "meta": { "source": "independent", "type": "pentest", "product": "ZXEDM iEMS",
            "version": "ElasticNet_UME_R32_V16.26.32.05", "product_ssg": "万建民10336477" }
}
```

### GET /api/tickets/{ticket_id} ／ GET …/tickets（key 本人列表）／ GET /api/admin/projects/{pid}/tickets

响应体（TicketOut）**新增成员 `meta`**：新建单为完整 Meta 对象（值 = 提交时快照）；存量单为 `null`。

```jsonc
{ "id": "…", "seq": 12, "seq_label": "#012", "meta": { "…" : "…" }, "…": "001 原有字段不变" }
```

- 编辑工单（PATCH）：`meta` 必填（与创建同规则）；可补填存量单的缺失 meta
- 工单与模板零耦合：模板后续任何变化不影响已提交工单返回的 meta（快照）

## 2. 模板

套用模板 = 前端取列表值填充表单，**无独立端点**（research D-8）。

### GET /api/projects/{project_id}/templates

列出当前身份在项目内的可见模板集（可见=可用，FR-012）。

- 身份：`key`（需可进入项目）或 `admin`
- key 可见：自己创建的全部 + 他人 `is_shared=true` + 管理员项目级；他人私有不可见；属主 key 已失效（吊销/过期/删记录）的模板不出现在结果中（D-7 过滤）
- admin 可见：项目内全部项目级模板 + 测试人员已共享模板；他人私有不可见
- 项目不可进入（无授权/非 active）→ 403（key）/ 项目不存在或已软删 → 404（admin）

```jsonc
// 200 TemplateOut[]
{
  "id": "…",
  "name": "ZXEDM iEMS 标准模板",
  "scope": "project",             // project=管理员项目级 | personal=个人（含已共享，用 shared 字段区分）
  "shared": false,                // 仅 scope=personal 有意义
  "meta": { "…" : "…" },
  "created_by": { "type": "key", "id": "…", "display_name": "张三" },  // type: admin|key
  "is_mine": true,                // 当前会话是否属主（前端显隐编辑/删除入口）
  "can_edit": true,               // 服务端权威判定 = is_mine
  "can_delete": true,             // = is_mine || (admin 且非本人未共享私有——他人私有本就不可见)
  "created_at": "…", "updated_at": "…"
}
```

### POST /api/projects/{project_id}/templates

创建模板。身份：`admin`（→ scope=project，`shared` 忽略恒 false）或 `key`（→ scope=personal，需可进入项目）。

```jsonc
// 201 TemplateIn
{ "name": "ZXEDM iEMS 标准模板", "shared": false, "meta": { "…" : "…" } }
```

- 校验：`name` strip 后非空、≤100；meta 同通用语义校验；重名允许（FR-015）
- 201 返回 TemplateOut；校验失败 400；项目不可进入 403/404

### PATCH /api/templates/{template_id}

属主编辑：`name` / `meta` / `shared`（共享开关，FR-011；仅 scope=personal 可传，project 级传 `shared` 忽略）。全量可选传，传则校验。

- 身份：仅属主（admin 属主或 key 属主）；非属主一律 **404**（不泄露存在性，沿工单口径）；不存在/跨项目 → 404
- key 属主自身 key 已失效 → 会话本已无效（401）
- 200 返回 TemplateOut；取消共享/修改字段不影响任何已提交工单

### DELETE /api/templates/{template_id}

删除模板（FR-014：属主或任意管理员；测试人员不可删他人模板含共享的）。

- 身份：模板属主，或 `admin`（任意项目级/已共享模板）；其余（含 key 删他人共享模板）→ **404**；key × 他人私有模板本就不可见 → 404
- 204；不影响任何已提交工单

## 3. 管理端联动：key 失效级联（FR-016 / research D-7）

- `POST /api/admin/keys/{key_id}/revoke` 与 `DELETE /api/admin/keys/{key_id}`：响应体不变，**副作用新增**——同事务内物理删除该 key 名下全部模板（含共享中的）
- 自然过期 key 的模板：不经管理端点即从 `GET …/templates` 对所有人消失（读时过滤）
