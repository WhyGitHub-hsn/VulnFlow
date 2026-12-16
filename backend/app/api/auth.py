"""认证路由（T017 / T022）：管理员登录、key 登录、登出、当前身份。"""

import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session as DBSession

from app.core.config import get_settings
from app.core.security import (
    Principal,
    clear_session_cookie,
    get_current_principal,
    issue_session,
    login_admin,
    login_key,
    revoke_current_session,
    set_session_cookie,
)
from app.db import get_db
from app.models import (
    PROJECT_ACTIVE,
    KeyProjectGrant,
    Project,
    utcnow,
)
from app.schemas.auth import AdminLoginIn, KeyLoginIn, MeOut, ProjectBrief

router = APIRouter()

_KEY_ERRORS = {
    "invalid": "key 无效",
    "revoked": "key 已吊销",
    "expired": "key 已过期",
}


def _active_projects_for_key(db: DBSession, key_id: uuid.UUID) -> list[tuple[Project, str]]:
    """返回 (项目, 操作授权级别) 列表；级别来自授权行（缺省 edit_delete 兼容）。"""
    rows = (
        db.execute(
            select(Project, KeyProjectGrant.operation_level)
            .join(KeyProjectGrant, KeyProjectGrant.project_id == Project.id)
            .where(
                KeyProjectGrant.key_id == key_id,
                Project.status == PROJECT_ACTIVE,
            )
            .order_by(Project.created_at)
        )
        .all()
    )
    return [(p, level or "edit_delete") for p, level in rows]


@router.post("/admin/login")
def admin_login(
    payload: AdminLoginIn, response: Response, db: DBSession = Depends(get_db)
) -> dict:
    admin = login_admin(db, payload.username, payload.password)
    if admin is None:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    settings = get_settings()
    token = issue_session(
        db,
        principal_type="admin",
        admin_id=admin.id,
        expires_at=utcnow() + timedelta(hours=settings.session_ttl_hours),
    )
    set_session_cookie(response, token)
    return {"principal": "admin", "display_name": admin.username}


@router.post("/key/login")
def key_login(
    payload: KeyLoginIn, response: Response, db: DBSession = Depends(get_db)
) -> dict:
    result = login_key(db, payload.key)
    if isinstance(result, str):
        raise HTTPException(status_code=401, detail=_KEY_ERRORS[result])
    key = result

    projects = _active_projects_for_key(db, key.id)
    if not projects:
        # 授权清空视同失效（data-model 派生规则）
        raise HTTPException(status_code=401, detail="key 已无可用项目授权，请联系管理员")

    token = issue_session(db, principal_type="key", key_id=key.id)
    set_session_cookie(response, token)

    body: dict = {"principal": "key", "display_name": key.display_name}
    if len(projects) == 1:
        body["redirect_project_id"] = projects[0][0].id
    body["projects"] = [
        {"id": p.id, "name": p.name, "operation_level": level} for p, level in projects
    ]
    return body


@router.post("/logout", status_code=204)
def logout(
    request: Request, response: Response, db: DBSession = Depends(get_db)
) -> None:
    revoke_current_session(db, request)
    clear_session_cookie(response)


@router.get("/me", response_model=MeOut)
def me(
    request: Request,
    principal: Principal = Depends(get_current_principal),
    db: DBSession = Depends(get_db),
) -> MeOut:
    body = MeOut(principal=principal.principal_type, display_name=principal.display_name)
    if principal.principal_type == "key":
        projects = _active_projects_for_key(db, principal.key_id)
        body.projects = [ProjectBrief(id=p.id, name=p.name, operation_level=level) for p, level in projects]
        if len(projects) == 1:
            body.redirect_project_id = projects[0][0].id
        body.expires_at = principal.key.expires_at
    return body
