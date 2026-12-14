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
)
from app.db import get_db
from app.models import PROJECT_ACTIVE, ApiKey, Project, Ticket, Upload, utcnow
from app.schemas.ticket import TicketIn, TicketOut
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
        payload=ticket.payload,
        steps_html=ticket.steps_html,
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
        created_by={"key_id": ticket.created_by_key_id, "display_name": display_name},
    )


def _require_project_access(db: DBSession, principal: Principal, project_id: uuid.UUID) -> Project:
    if not key_can_access_project(db, principal.key_id, project_id):
        raise _FORBIDDEN_PROJECT
    return db.get(Project, project_id)


def _validate_and_clean(db: DBSession, principal: Principal, payload: TicketIn) -> dict:
    """服务端权威校验：CVSS 重算、步骤消毒、外链图片剥除（FR-021/026、D-08）。"""
    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="漏洞标题不能为空")

    try:
        score, severity = calculate(payload.cvss_vector)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    steps = sanitize_steps_html(payload.steps_html)
    # 剥除不属于本 key 上传的图片（默认拒绝）
    if steps:
        upload_ids = extract_upload_ids(steps)
        owned = set(
            db.scalars(
                select(Upload.id).where(
                    Upload.id.in_(upload_ids),
                    Upload.uploaded_by_key_id == principal.key_id,
                )
            ).all()
        )
        import re as _re

        steps = _re.sub(
            r'<img data-upload-id="([^"]+)"[^>]*>',
            lambda m: m.group(0) if m.group(1) in {str(u) for u in owned} else "",
            steps,
        )

    return {
        "target": payload.target,
        "title": title,
        "cvss_vector": payload.cvss_vector,
        "cvss_score": score,
        "severity": severity,
        "description": payload.description,
        "location": payload.location,
        "payload": payload.payload,
        "steps_html": steps,
    }


def _link_uploads(db: DBSession, principal: Principal, ticket: Ticket) -> None:
    if ticket.steps_html:
        upload_ids = extract_upload_ids(ticket.steps_html)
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
    principal: Principal = Depends(get_current_key),
    db: DBSession = Depends(get_db),
) -> None:
    """删除本人工单（FR-027）；编号不回收（FR-025）；内嵌图片回归暂挂态。"""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None or ticket.created_by_key_id != principal.key_id:
        raise HTTPException(status_code=404, detail="工单不存在")
    db.execute(
        Upload.__table__.update()
        .where(Upload.ticket_id == ticket_id)
        .values(ticket_id=None)
    )
    db.delete(ticket)
    db.commit()
