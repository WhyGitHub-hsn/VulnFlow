# API Contract: 漏洞提单平台（VulnFlow）

日期：2026-12-14 ｜ 特性：001-vuln-ticket-platform ｜ 前置：data-model.md

REST 约定：前缀 `/api`；JSON 主体；认证经 `vulnflow_session` Cookie（登录接口 `Set-Cookie`）；错误统一 `{ "detail": "<中文可操作提示>" }` + 标准 HTTP 状态码（401 未登录/会话失效、403 已登录但无权限、404 资源不存在或不可见）。实现时以 FastAPI 生成的 OpenAPI 为准，本文是契约基准与验收依据。

## 通用语义

- **角色守卫**：`/api/admin/*` 仅管理员；测试人员接口按「key 可登录 + 项目授权」双重判定（data-model 派生规则）。
- **会话失效**：任何接口在会话无效时返回 401，前端统一跳登录页。
- **一次性数据**：签发 key 的响应含明文，仅此一次；重复获取返回 410。

## 1. 认证

| 方法 | 路径 | 角色 | 说明 |
|------|------|------|------|
| POST | /api/auth/admin/login | 公开 | 管理员账号密码登录 |
| POST | /api/auth/key/login | 公开 | 测试人员 key 登录 |
| POST | /api/auth/logout | 已登录 | 注销当前会话 |
| GET | /api/auth/me | 已登录 | 当前身份 + 可进入的项目 |

```jsonc
// POST /api/auth/admin/login  { "username": "admin", "password": "…" }
// → 200 { "principal": "admin", "display_name": "admin" }            + Set-Cookie
// → 401 { "detail": "用户名或密码错误" }

// POST /api/auth/key/login  { "key": "vf_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx" }
// → 200 单项目  { "principal": "key", "display_name": "张三",
//                 "redirect_project_id": "u1…" }                      // 直达
// → 200 多项目  { "principal": "key", "display_name": "张三",
//                 "projects": [ { "id": "u1…", "name": "演练-A" },
//                               { "id": "u2…", "name": "演练-B" } ] } // 先选择
// → 401 { "detail": "key 无效" } | { "detail": "key 已过期" } | { "detail": "key 已吊销" }
```

`GET /api/auth/me` → 200 `{ "principal": "key"|"admin", "display_name": "…", "projects": [...], "expires_at": "…" }`

## 2. 管理员：项目

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/admin/projects | 列表（不含 deleted；含各项目工单数、有效 key 数） |
| POST | /api/admin/projects | 创建 `{ "name": 必填≤200, "remark": 可选 }` |
| GET | /api/admin/projects/{id} | 详情；archived 可读 |
| POST | /api/admin/projects/{id}/archive | 归档（幂等）；body `{ "archive": true\|false }` |
| DELETE | /api/admin/projects/{id} | 软删；**必须**带确认头 `X-Confirm: DELETE` 否则 428（前端弹窗仍要求手输项目名，HTTP 头不允许非 ASCII） |

## 3. 管理员：key 与授权

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /api/admin/projects/{id}/keys | 项目内签发（主入口）；可同时勾选其他项目 |
| GET | /api/admin/keys | 全量汇总；query: `status=active\|revoked\|expired`、`project_id` |
| POST | /api/admin/keys/{id}/revoke | 吊销（幂等）；同时撤销其全部会话 |
| POST | /api/admin/keys/{id}/grants | `{ "project_id": "…", "action": "grant"\|"revoke" }` |

```jsonc
// POST /api/admin/projects/{id}/keys
// { "display_name": "张三", "expires_days": 7, "extra_project_ids": ["u2…"] }
// → 201
// { "key_id": "k1…", "display_name": "张三", "expires_at": "2026-12-21T00:00:00Z",
//   "granted_project_ids": ["u1…","u2…"],
//   "plaintext_key": "vf_9tR2…",            // ⚠ 仅本次返回，服务器不留存
//   "login_url": "http://<host>/login?key=vf_9tR2…" }
// → 410 之后任何重复获取明文的请求
```

## 4. 测试人员：项目与工单

| 方法 | 路径 | 角色 | 说明 |
|------|------|------|------|
| GET | /api/projects | key | 我可进入的项目（active 且有授权） |
| GET | /api/projects/{id}/tickets | key | **仅本人**工单，按 seq 倒序 |
| POST | /api/projects/{id}/tickets | key | 提单（见下） |
| GET | /api/tickets/{id} | 提交人或管理员 | 提交人只能取自己的 |
| PATCH | /api/tickets/{id} | 提交人 | 编辑本人工单；vector 变更则服务端重算分数/等级 |
| DELETE | /api/tickets/{id} | 提交人 | 删除本人工单（seq 不回收） |
| GET | /api/admin/projects/{id}/tickets | 管理员 | 项目**全部**工单 + 提交人姓名（archived 只读可看） |

```jsonc
// POST /api/projects/{id}/tickets
// { "target": "http://10.0.0.8/admin", "title": "后台弱口令",
//   "cvss_vector": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
//   "description": "…", "location": "/admin/login",
//   "payload": "admin/admin123", "steps_html": "<p>1. 打开…</p><img data-upload-id=\"up…\">" }
// → 201
// { "id": "t1…", "seq": 1, "seq_label": "#001",
//   "cvss_score": 9.8, "severity": "critical",        // 服务端计算，忽略客户端值
//   "created_by": { "key_id": "k1…", "display_name": "张三" }, "created_at": "…" }
// → 400 { "detail": "漏洞标题不能为空" } / { "detail": "CVSS 向量无效：缺少 A 度量项" }
```

- 隔离断言：key 会话 `GET /api/tickets/{他人工单id}` → **404**（与不存在同响应，不泄露存在性）。
- `GET /api/admin/projects/{id}/tickets` 返回项额外含 `created_by.display_name`；同项目内重复漏洞不去重（FR-030）。

## 5. 上传

| 方法 | 路径 | 角色 | 说明 |
|------|------|------|------|
| POST | /api/projects/{id}/uploads | key | multipart 单文件；≤5MB；png/jpeg/webp/gif（魔数校验） |
| GET | /api/uploads/{id} | 见 data-model 授权规则 | 返回图片内容；默认拒绝 |

```jsonc
// POST /api/projects/{id}/uploads  (multipart: file=<二进制>)
// → 201 { "upload_id": "up…", "original_name": "step1.png", "size_bytes": 183244 }
// → 400 { "detail": "仅支持 png/jpg/webp/gif" } | { "detail": "图片不能超过 5MB" }
```

## 6. 静态资源

- `/` 起由应用同端口服务 SPA 静态文件（history 路由 fallback 到 `index.html`）。
- **不存在公开的 uploads 静态目录**（research D-08）。
