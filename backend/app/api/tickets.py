"""测试人员工单路由（T028）：提交/我的列表/详情；编辑与删除在 US5 补充（T037）。"""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session as DBSession

from app.core.cvss import calculate
from app.core.security import (
    Principal,
    get_current_key,
    get_current_principal,
    key_can_access_project,
    key_grant_level,
)
from app.db import get_db
from app.models import (
    OP_EDIT_DELETE,
    OP_VIEW,
    PRINCIPAL_ADMIN,
    PROJECT_ACTIVE,
    ApiKey,
    Project,
    Ticket,
    Upload,
    utcnow,
)
from app.schemas.ticket import TicketIn, TicketMetaOut, TicketOut
from app.services.meta import validate_meta
from app.services.numbering import allocate_seq
from app.services.sanitize import extract_upload_ids, sanitize_steps_html

router = APIRouter()

_FORBIDDEN_PROJECT = HTTPException(status_code=403, detail="无权访问该项目或项目已归档")


def _ticket_out(db: DBSession, ticket: Ticket) -> TicketOut:
    key = db.get(ApiKey, ticket.created_by_key_id)
    display_name = key.display_name if key else "（已删除）"
    return TicketOut(
        id=ticket.id,
        seq=ticket.seq,
        seq_label=f"#{ticket.seq:03d}",
        project_id=ticket.project_id,
        target=ticket.target,
        title=ticket.title,
        cvss_vector=ticket.cvss_vector,
        cvss_score=float(ticket.cvss_score),
        severity=ticket.severity,
        description=ticket.description,
        location=ticket.location,
        trigger_condition=ticket.trigger_condition,
        payload=ticket.payload,
        steps_html=ticket.steps_html,
        fix_suggestion=ticket.fix_suggestion,
        meta=(
            TicketMetaOut(
                source=ticket.meta_source,
                type=ticket.meta_type,
                product=ticket.meta_product,
                version=ticket.meta_version,
                product_ssg=ticket.meta_product_ssg,
            )
            if ticket.meta_source is not None
            else None  # 存量工单（002 上线前）无 meta，详情显示「未填写」
        ),
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
        created_by={"key_id": ticket.created_by_key_id, "display_name": display_name},
    )


def _require_project_access(db: DBSession, principal: Principal, project_id: uuid.UUID) -> Project:
    if not key_can_access_project(db, principal.key_id, project_id):
        raise _FORBIDDEN_PROJECT
    return db.get(Project, project_id)


def _validate_and_clean(db: DBSession, principal: Principal, payload: TicketIn) -> dict:
    """服务端权威校验：CVSS 重算、富文本消毒、外链/越权图片剥除（FR-021/026、D-08）。

    富文本字段（steps_html/description/location/payload）：内容形似 HTML
    （Tiptap 产物）时统一走消毒白名单；纯文本（历史数据）原样保留。
    """
    import re as _re

    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="漏洞标题不能为空")

    # meta 校验在 CVSS 校验旁（FR-005 必填）；自由字段原样返回，服务端零改写
    meta_fields = validate_meta(payload.meta)

    try:
        score, severity = calculate(payload.cvss_vector)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    def sanitize_rich(value: str | None) -> str:
        if value and value.lstrip().startswith("<"):
            return sanitize_steps_html(value)
        return value or ""

    rich_fields = {
        "steps_html": sanitize_steps_html(payload.steps_html),
        "description": sanitize_rich(payload.description),
        "location": sanitize_rich(payload.location),
        "trigger_condition": sanitize_rich(payload.trigger_condition),
        "payload_field": sanitize_rich(payload.payload),
        "fix_suggestion": sanitize_rich(payload.fix_suggestion),
    }

    # 剥除不属于本 key 上传的图片（默认拒绝），四个字段一并校验
    all_ids = extract_upload_ids("".join(rich_fields.values()))
    owned: set[str] = set()
    if all_ids:
        owned = {
            str(u)
            for u in db.scalars(
                select(Upload.id).where(
                    Upload.id.in_(all_ids),
                    Upload.uploaded_by_key_id == principal.key_id,
                )
            ).all()
        }
    if all_ids:
        img_re = _re.compile(r'<img data-upload-id="([^"]+)"[^>]*>')
        rich_fields = {
            name: img_re.sub(lambda m: m.group(0) if m.group(1) in owned else "", html)
            for name, html in rich_fields.items()
        }

    return {
        "target": payload.target,
        "title": title,
        "cvss_vector": payload.cvss_vector,
        "cvss_score": score,
        "severity": severity,
        **meta_fields,
        "description": rich_fields["description"],
        "location": rich_fields["location"],
        "trigger_condition": rich_fields["trigger_condition"],
        "payload": rich_fields["payload_field"],
        "steps_html": rich_fields["steps_html"],
        "fix_suggestion": rich_fields["fix_suggestion"],
    }


def _link_uploads(db: DBSession, principal: Principal, ticket: Ticket) -> None:
    """回链本 key 上传的图片到工单（六个富文本字段一并收集）。"""
    html_all = "".join(
        getattr(ticket, field) or ""
        for field in (
            "steps_html",
            "description",
            "location",
            "trigger_condition",
            "payload",
            "fix_suggestion",
        )
    )
    upload_ids = extract_upload_ids(html_all)
    if upload_ids:
        db.execute(
            Upload.__table__.update()
            .where(
                Upload.id.in_(upload_ids),
                Upload.uploaded_by_key_id == principal.key_id,
                Upload.ticket_id.is_(None),
            )
            .values(ticket_id=ticket.id)
        )


@router.post("/projects/{project_id}/tickets", response_model=TicketOut, status_code=201)
def create_ticket(
    project_id: uuid.UUID,
    payload: TicketIn,
    principal: Principal = Depends(get_current_key),
    db: DBSession = Depends(get_db),
) -> TicketOut:
    project = _require_project_access(db, principal, project_id)
    if project.status != PROJECT_ACTIVE:
        raise _FORBIDDEN_PROJECT
    if key_grant_level(db, principal.key_id, project_id) == OP_VIEW:
        raise HTTPException(status_code=403, detail="当前 key 对该项目为仅浏览权限，不能提交工单")

    cleaned = _validate_and_clean(db, principal, payload)
    seq = allocate_seq(db, project_id)
    ticket = Ticket(
        project_id=project_id,
        seq=seq,
        created_by_key_id=principal.key_id,
        **cleaned,
    )
    db.add(ticket)
    db.flush()
    _link_uploads(db, principal, ticket)
    db.commit()
    db.refresh(ticket)
    return _ticket_out(db, ticket)


@router.get("/projects/{project_id}/tickets", response_model=list[TicketOut])
def list_my_tickets(
    project_id: uuid.UUID,
    principal: Principal = Depends(get_current_key),
    db: DBSession = Depends(get_db),
) -> list[TicketOut]:
    _require_project_access(db, principal, project_id)
    tickets = (
        db.execute(
            select(Ticket)
            .where(Ticket.project_id == project_id, Ticket.created_by_key_id == principal.key_id)
            .order_by(Ticket.seq.desc())
        )
        .scalars()
        .all()
    )
    return [_ticket_out(db, t) for t in tickets]


def _get_visible_ticket(
    db: DBSession, principal: Principal, ticket_id: uuid.UUID
) -> Ticket:
    """越权与不存在同响应 404，不泄露存在性（FR-028 / contracts §4）。"""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="工单不存在")
    if principal.principal_type == "key":
        if ticket.created_by_key_id != principal.key_id:
            raise HTTPException(status_code=404, detail="工单不存在")
        if not key_can_access_project(db, principal.key_id, ticket.project_id):
            raise HTTPException(status_code=404, detail="工单不存在")
    return ticket


@router.get("/tickets/{ticket_id}", response_model=TicketOut)
def get_ticket(
    ticket_id: uuid.UUID,
    principal: Principal = Depends(get_current_principal),
    db: DBSession = Depends(get_db),
) -> TicketOut:
    """工单详情：允许管理员与提交人 key 两种身份（越权一律 404）。"""
    ticket = _get_visible_ticket(db, principal, ticket_id)
    return _ticket_out(db, ticket)


@router.patch("/tickets/{ticket_id}", response_model=TicketOut)
def update_ticket(
    ticket_id: uuid.UUID,
    payload: TicketIn,
    principal: Principal = Depends(get_current_key),
    db: DBSession = Depends(get_db),
) -> TicketOut:
    """编辑本人工单（FR-027）；vector 变更后服务端重算分数与等级。"""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None or ticket.created_by_key_id != principal.key_id:
        raise HTTPException(status_code=404, detail="工单不存在")
    if key_grant_level(db, principal.key_id, ticket.project_id) == OP_VIEW:
        raise HTTPException(status_code=403, detail="当前 key 对该项目为仅浏览权限，不能编辑工单")

    cleaned = _validate_and_clean(db, principal, payload)
    for field, value in cleaned.items():
        setattr(ticket, field, value)
    ticket.updated_at = utcnow()
    db.flush()
    _link_uploads(db, principal, ticket)
    db.commit()
    db.refresh(ticket)
    return _ticket_out(db, ticket)


@router.delete("/tickets/{ticket_id}", status_code=204)
def delete_ticket(
    ticket_id: uuid.UUID,
    principal: Principal = Depends(get_current_principal),
    db: DBSession = Depends(get_db),
) -> None:
    """删除工单：管理员可删任意工单；key 仅可删本人工单且操作授权须含删除。

    编号不回收（FR-025）；内嵌图片回归暂挂态。
    """
    ticket = db.get(Ticket, ticket_id)
    if principal.principal_type == PRINCIPAL_ADMIN:
        if ticket is None:
            raise HTTPException(status_code=404, detail="工单不存在")
    else:
        if ticket is None or ticket.created_by_key_id != principal.key_id:
            raise HTTPException(status_code=404, detail="工单不存在")
        if key_grant_level(db, principal.key_id, ticket.project_id) != OP_EDIT_DELETE:
            raise HTTPException(status_code=403, detail="当前 key 的操作授权不包含删除")
    db.execute(
        Upload.__table__.update()
        .where(Upload.ticket_id == ticket_id)
        .values(ticket_id=None)
    )
    db.delete(ticket)
    db.commit()
