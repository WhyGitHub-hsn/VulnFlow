"""模板路由（002 contracts §2）：list/create/patch/delete。

越权与不存在同响应 404，不泄露存在性（沿工单口径）；key 视角「可用即可见」
（FR-012），属主 key 失效的模板对所有人不可见（research D-7 读时过滤）。
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session as DBSession

from app.core.security import (
    Principal,
    get_current_principal,
    key_can_access_project,
)
from app.db import get_db
from app.models import (
    KEY_ACTIVE,
    PRINCIPAL_ADMIN,
    PRINCIPAL_KEY,
    PROJECT_DELETED,
    SCOPE_PERSONAL,
    AdminUser,
    ApiKey,
    Project,
    Template,
    utcnow,
)
from app.schemas.template import TemplateIn, TemplateOut, TemplatePatchIn
from app.services.meta import validate_meta

router = APIRouter()

_FORBIDDEN_PROJECT = HTTPException(status_code=403, detail="无权访问该项目或项目已归档")
_NOT_FOUND = HTTPException(status_code=404, detail="模板不存在")


def _owner_key_usable_filter(now):
    """属主 key 仍可用（active/未删/未过期）；项目级模板（owner_key 为 NULL）恒真。"""
    return or_(
        Template.owner_key_id.is_(None),
        Template.owner_key_id.in_(
            select(ApiKey.id).where(
                ApiKey.status == KEY_ACTIVE,
                ApiKey.deleted_at.is_(None),
                ApiKey.expires_at > now,
            )
        ),
    )


def _visible_filter(principal: Principal):
    """可见范围 = 可用范围（FR-012），按 data-model 权限矩阵。"""
    if principal.principal_type == PRINCIPAL_ADMIN:
        # 管理员：项目级 + 已共享；他人私有不可见
        return or_(
            Template.owner_admin_id.is_not(None),
            Template.is_shared.is_(True),
        )
    # 测试人员：自己的 + 共享给自己的 + 项目级
    return or_(
        Template.owner_key_id == principal.key_id,
        Template.is_shared.is_(True),
        Template.owner_admin_id.is_not(None),
    )


def _require_project(db: DBSession, principal: Principal, project_id: uuid.UUID) -> Project:
    """项目闸门：key 需有效授权且项目 active；admin 拒绝已软删项目。"""
    project = db.get(Project, project_id)
    if principal.principal_type == PRINCIPAL_ADMIN:
        if project is None or project.status == PROJECT_DELETED:
            raise HTTPException(status_code=404, detail="项目不存在")
        return project
    if project is None or not key_can_access_project(db, principal.key_id, project_id):
        raise _FORBIDDEN_PROJECT
    return project


def _template_out(db: DBSession, principal: Principal, t: Template) -> TemplateOut:
    if t.owner_admin_id is not None:
        owner_admin = db.get(AdminUser, t.owner_admin_id)
        created_by = {
            "type": "admin",
            "id": t.owner_admin_id,
            "display_name": owner_admin.username if owner_admin else "（已删除）",
        }
        is_mine = (
            principal.principal_type == PRINCIPAL_ADMIN and t.owner_admin_id == principal.admin_id
        )
    else:
        owner_key = db.get(ApiKey, t.owner_key_id)
        created_by = {
            "type": "key",
            "id": t.owner_key_id,
            "display_name": owner_key.display_name if owner_key else "（已删除）",
        }
        is_mine = principal.principal_type == PRINCIPAL_KEY and t.owner_key_id == principal.key_id
    is_admin = principal.principal_type == PRINCIPAL_ADMIN
    return TemplateOut(
        id=t.id,
        name=t.name,
        scope=t.scope,
        shared=t.is_shared if t.scope == SCOPE_PERSONAL else False,
        meta={
            "source": t.meta_source,
            "type": t.meta_type,
            "product": t.meta_product,
            "version": t.meta_version,
            "product_ssg": t.meta_product_ssg,
        },
        created_by=created_by,
        is_mine=is_mine,
        can_edit=is_mine,
        can_delete=is_mine or is_admin,
        created_at=t.created_at,
        updated_at=t.updated_at,
    )


@router.get("/projects/{project_id}/templates", response_model=list[TemplateOut])
def list_templates(
    project_id: uuid.UUID,
    principal: Principal = Depends(get_current_principal),
    db: DBSession = Depends(get_db),
) -> list[TemplateOut]:
    """当前身份在项目内的可见模板集（可见=可用）。"""
    _require_project(db, principal, project_id)
    rows = (
        db.execute(
            select(Template)
            .where(
                Template.project_id == project_id,
                _visible_filter(principal),
                _owner_key_usable_filter(utcnow()),
            )
            .order_by(Template.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [_template_out(db, principal, t) for t in rows]


def _check_name(name: str | None) -> str:
    if name is None or not name.strip():
        raise HTTPException(status_code=400, detail="模板名称不能为空")
    return name


@router.post("/projects/{project_id}/templates", response_model=TemplateOut, status_code=201)
def create_template(
    project_id: uuid.UUID,
    payload: TemplateIn,
    principal: Principal = Depends(get_current_principal),
    db: DBSession = Depends(get_db),
) -> TemplateOut:
    """创建模板：admin → 项目级（shared 忽略恒 false）；key → 个人。"""
    project = _require_project(db, principal, project_id)
    name = _check_name(payload.name)
    meta_fields = validate_meta(payload.meta)

    if principal.principal_type == PRINCIPAL_ADMIN:
        template = Template(
            project_id=project.id, name=name, owner_admin_id=principal.admin_id,
            is_shared=False, **meta_fields,
        )
    else:
        template = Template(
            project_id=project.id, name=name, owner_key_id=principal.key_id,
            is_shared=payload.shared, **meta_fields,
        )
    db.add(template)
    db.commit()
    db.refresh(template)
    return _template_out(db, principal, template)


@router.delete("/templates/{template_id}", status_code=204)
def delete_template(
    template_id: uuid.UUID,
    principal: Principal = Depends(get_current_principal),
    db: DBSession = Depends(get_db),
) -> None:
    """删除模板（FR-014）：属主或任意管理员；其余一律 404（含他人共享模板）。

    模板与工单零引用，删除不影响任何已提交工单（快照语义）。
    """
    template = db.get(Template, template_id)
    if template is None:
        raise _NOT_FOUND
    is_owner = (
        template.owner_admin_id == principal.admin_id
        if principal.principal_type == PRINCIPAL_ADMIN
        else template.owner_key_id == principal.key_id
    )
    if not is_owner and principal.principal_type != PRINCIPAL_ADMIN:
        raise _NOT_FOUND
    db.delete(template)
    db.commit()


@router.patch("/templates/{template_id}", response_model=TemplateOut)
def update_template(
    template_id: uuid.UUID,
    payload: TemplatePatchIn,
    principal: Principal = Depends(get_current_principal),
    db: DBSession = Depends(get_db),
) -> TemplateOut:
    """属主编辑（FR-013）：名称/meta/共享开关可选传；非属主 404 不泄露存在性。

    项目级模板传 shared 被忽略（contracts §2）；任何修改不影响已提交工单。
    """
    template = db.get(Template, template_id)
    if template is None:
        raise _NOT_FOUND
    is_owner = (
        template.owner_admin_id == principal.admin_id
        if principal.principal_type == PRINCIPAL_ADMIN
        else template.owner_key_id == principal.key_id
    )
    if not is_owner:
        raise _NOT_FOUND

    if payload.name is not None:
        template.name = _check_name(payload.name)
    if payload.meta is not None:
        meta_fields = validate_meta(payload.meta)
        for field, value in meta_fields.items():
            setattr(template, field, value)
    if payload.shared is not None and template.scope == SCOPE_PERSONAL:
        template.is_shared = payload.shared
    template.updated_at = utcnow()
    db.commit()
    db.refresh(template)
    return _template_out(db, principal, template)
