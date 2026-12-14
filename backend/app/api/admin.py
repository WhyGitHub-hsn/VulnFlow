"""管理员路由（T018/T019）：项目与临时 key 管理。"""

import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session as DBSession

from app.core.config import get_settings
from app.core.security import (
    generate_key_plaintext,
    get_current_admin,
    revoke_key_sessions,
    sha256_hex,
    Principal,
)
from app.db import get_db
from app.models import (
    KEY_ACTIVE,
    KEY_REVOKED,
    PROJECT_ACTIVE,
    PROJECT_ARCHIVED,
    PROJECT_DELETED,
    ApiKey,
    KeyProjectGrant,
    Project,
    ProjectCounter,
    Ticket,
    utcnow,
)

from app.schemas.apikey import GrantResultOut, IssueKeyIn, KeyAdjustIn, KeyCreatedOut, KeyOut
from app.schemas.project import ArchiveIn, ProjectIn, ProjectOut

router = APIRouter()


# ---------------- 工具 ----------------


def _get_project(db: DBSession, project_id: uuid.UUID, allow_deleted: bool = False) -> Project:
    project = db.get(Project, project_id)
    if project is None or (project.status == PROJECT_DELETED and not allow_deleted):
        raise HTTPException(status_code=404, detail="项目不存在")
    return project


def key_status(key: ApiKey) -> str:
    """派生态：revoked > expired > active（data-model）。"""
    if key.status == KEY_REVOKED:
        return "revoked"
    if utcnow() >= key.expires_at:
        return "expired"
    return "active"


def _key_out(db: DBSession, key: ApiKey) -> KeyOut:
    project_ids = db.scalars(
        select(KeyProjectGrant.project_id).where(KeyProjectGrant.key_id == key.id)
    ).all()
    return KeyOut(
        id=key.id,
        display_name=key.display_name,
        status=key_status(key),
        expires_at=key.expires_at,
        created_at=key.created_at,
        project_ids=list(project_ids),
    )


# ---------------- 项目 ----------------


@router.get("/projects", response_model=list[ProjectOut])
def list_projects(
    _: Principal = Depends(get_current_admin), db: DBSession = Depends(get_db)
) -> list[ProjectOut]:
    projects = (
        db.execute(
            select(Project)
            .where(Project.status != PROJECT_DELETED)
            .order_by(Project.created_at)
        )
        .scalars()
        .all()
    )
    out: list[ProjectOut] = []
    for p in projects:
        ticket_count = db.scalar(
            select(func.count()).select_from(Ticket).where(Ticket.project_id == p.id)
        )
        active_key_count = db.scalar(
            select(func.count())
            .select_from(KeyProjectGrant)
            .join(ApiKey, ApiKey.id == KeyProjectGrant.key_id)
            .where(KeyProjectGrant.project_id == p.id, ApiKey.status == KEY_ACTIVE)
        )
        out.append(
            ProjectOut(
                id=p.id,
                name=p.name,
                remark=p.remark,
                status=p.status,
                created_at=p.created_at,
                ticket_count=ticket_count or 0,
                active_key_count=active_key_count or 0,
            )
        )
    return out


@router.post("/projects", response_model=ProjectOut, status_code=201)
def create_project(
    payload: ProjectIn, _: Principal = Depends(get_current_admin), db: DBSession = Depends(get_db)
) -> ProjectOut:
    project = Project(name=payload.name, remark=payload.remark)
    db.add(project)
    db.flush()
    db.add(ProjectCounter(project_id=project.id, next_seq=1))
    db.commit()
    db.refresh(project)
    return ProjectOut(
        id=project.id,
        name=project.name,
        remark=project.remark,
        status=project.status,
        created_at=project.created_at,
    )


@router.get("/projects/{project_id}", response_model=ProjectOut)
def get_project(
    project_id: uuid.UUID, _: Principal = Depends(get_current_admin), db: DBSession = Depends(get_db)
) -> ProjectOut:
    p = _get_project(db, project_id)
    ticket_count = db.scalar(
        select(func.count()).select_from(Ticket).where(Ticket.project_id == p.id)
    )
    return ProjectOut(
        id=p.id,
        name=p.name,
        remark=p.remark,
        status=p.status,
        created_at=p.created_at,
        ticket_count=ticket_count or 0,
    )


@router.post("/projects/{project_id}/archive", response_model=ProjectOut)
def archive_project(
    project_id: uuid.UUID,
    payload: ArchiveIn,
    _: Principal = Depends(get_current_admin),
    db: DBSession = Depends(get_db),
) -> ProjectOut:
    p = _get_project(db, project_id)
    if payload.archive:
        p.status = PROJECT_ARCHIVED
        p.archived_at = utcnow()
    else:
        p.status = PROJECT_ACTIVE
        p.archived_at = None
    db.commit()
    db.refresh(p)
    return ProjectOut(id=p.id, name=p.name, remark=p.remark, status=p.status, created_at=p.created_at)


@router.delete("/projects/{project_id}", status_code=200)
def delete_project(
    project_id: uuid.UUID,
    x_confirm: str | None = Header(default=None),
    _: Principal = Depends(get_current_admin),
    db: DBSession = Depends(get_db),
) -> dict:
    p = _get_project(db, project_id, allow_deleted=True)
    if x_confirm != "DELETE":
        raise HTTPException(
            status_code=428, detail="删除为高危操作：请携带请求头 X-Confirm: DELETE 以确认"
        )
    p.status = PROJECT_DELETED
    p.deleted_at = utcnow()
    db.commit()
    return {"detail": "项目已删除"}


# ---------------- key 与授权 ----------------


@router.post("/projects/{project_id}/keys", response_model=KeyCreatedOut, status_code=201)
def issue_key(
    project_id: uuid.UUID,
    payload: IssueKeyIn,
    principal: Principal = Depends(get_current_admin),
    db: DBSession = Depends(get_db),
) -> KeyCreatedOut:
    project = _get_project(db, project_id)
    if project.status != PROJECT_ACTIVE:
        raise HTTPException(status_code=400, detail="项目已归档，不能签发 key")

    extra_ids = list(dict.fromkeys(payload.extra_project_ids))  # 去重保序
    extras: list[Project] = []
    for pid in extra_ids:
        if pid == project.id:
            continue
        p = db.get(Project, pid)
        if p is None or p.status != PROJECT_ACTIVE:
            raise HTTPException(status_code=400, detail="要追加授权的项目不存在或不可用")
        extras.append(p)

    settings = get_settings()
    plaintext = generate_key_plaintext()
    key = ApiKey(
        display_name=payload.display_name,
        key_hash=sha256_hex(plaintext),
        issued_by=principal.admin_id,
        expires_at=utcnow() + timedelta(days=payload.expires_days),
    )
    db.add(key)
    db.flush()
    for p in [project, *extras]:
        db.add(
            KeyProjectGrant(key_id=key.id, project_id=p.id, granted_by=principal.admin_id)
        )
    db.commit()

    granted_ids = [project.id, *(p.id for p in extras)]
    return KeyCreatedOut(
        key_id=key.id,
        display_name=key.display_name,
        created_at=key.created_at,
        expires_at=key.expires_at,
        granted_project_ids=granted_ids,
        plaintext_key=plaintext,
        login_url=f"{settings.base_url}/login?key={plaintext}",
    )


@router.get("/projects/{project_id}/keys", response_model=list[KeyOut])
def project_keys(
    project_id: uuid.UUID, _: Principal = Depends(get_current_admin), db: DBSession = Depends(get_db)
) -> list[KeyOut]:
    _get_project(db, project_id)
    keys = (
        db.execute(
            select(ApiKey)
            .join(KeyProjectGrant, KeyProjectGrant.key_id == ApiKey.id)
            .where(KeyProjectGrant.project_id == project_id)
            .order_by(ApiKey.created_at)
        )
        .scalars()
        .all()
    )
    return [_key_out(db, k) for k in keys]


@router.get("/projects/{project_id}/tickets", response_model=list[dict])
def project_tickets(
    project_id: uuid.UUID,
    _: Principal = Depends(get_current_admin),
    db: DBSession = Depends(get_db),
) -> list[dict]:
    """项目全部工单 + 提交人姓名（FR-029）；归档可只读；跨人员不去重（FR-030）。"""
    _get_project(db, project_id)
    tickets = (
        db.execute(
            select(Ticket)
            .where(Ticket.project_id == project_id)
            .order_by(Ticket.seq.desc())
        )
        .scalars()
        .all()
    )
    out: list[dict] = []
    for t in tickets:
        key = db.get(ApiKey, t.created_by_key_id)
        out.append(
            {
                "id": str(t.id),
                "seq": t.seq,
                "seq_label": f"#{t.seq:03d}",
                "project_id": str(t.project_id),
                "target": t.target,
                "title": t.title,
                "cvss_vector": t.cvss_vector,
                "cvss_score": float(t.cvss_score),
                "severity": t.severity,
                "created_at": t.created_at.isoformat(),
                "created_by": {
                    "key_id": str(t.created_by_key_id),
                    "display_name": key.display_name if key else "（已删除）",
                },
            }
        )
    return out


@router.get("/keys", response_model=list[KeyOut])
def list_keys(
    status: str | None = None,
    project_id: uuid.UUID | None = None,
    _: Principal = Depends(get_current_admin),
    db: DBSession = Depends(get_db),
) -> list[KeyOut]:
    query = select(ApiKey).order_by(ApiKey.created_at)
    keys = db.scalars(query).all()
    if project_id is not None:
        granted_ids = set(
            db.scalars(
                select(KeyProjectGrant.key_id).where(KeyProjectGrant.project_id == project_id)
            ).all()
        )
        keys = [k for k in keys if k.id in granted_ids]
    out = [_key_out(db, k) for k in keys]
    if status is not None:
        if status not in ("active", "revoked", "expired"):
            raise HTTPException(status_code=422, detail="status 仅支持 active/revoked/expired")
        out = [k for k in out if k.status == status]
    return out


@router.post("/keys/{key_id}/revoke", response_model=KeyOut)
def revoke_key(
    key_id: uuid.UUID, _: Principal = Depends(get_current_admin), db: DBSession = Depends(get_db)
) -> KeyOut:
    key = db.get(ApiKey, key_id)
    if key is None:
        raise HTTPException(status_code=404, detail="key 不存在")
    if key.status != KEY_REVOKED:  # 幂等
        key.status = KEY_REVOKED
        key.revoked_at = utcnow()
        db.commit()
        revoke_key_sessions(db, key.id)
    return _key_out(db, key)


@router.post("/keys/{key_id}/grants", response_model=GrantResultOut)
def adjust_grant(
    key_id: uuid.UUID,
    payload: KeyAdjustIn,
    principal: Principal = Depends(get_current_admin),
    db: DBSession = Depends(get_db),
) -> GrantResultOut:
    key = db.get(ApiKey, key_id)
    if key is None:
        raise HTTPException(status_code=404, detail="key 不存在")
    project = db.get(Project, payload.project_id)
    if project is None or project.status == PROJECT_DELETED:
        raise HTTPException(status_code=404, detail="项目不存在")

    existing = db.scalar(
        select(KeyProjectGrant).where(
            KeyProjectGrant.key_id == key_id,
            KeyProjectGrant.project_id == payload.project_id,
        )
    )
    if payload.action == "grant":
        if existing is None:
            db.add(
                KeyProjectGrant(
                    key_id=key_id,
                    project_id=payload.project_id,
                    granted_by=principal.admin_id,
                )
            )
            db.commit()
    else:
        if existing is not None:
            db.execute(
                delete(KeyProjectGrant).where(KeyProjectGrant.id == existing.id)
            )
            db.commit()

    granted_ids = db.scalars(
        select(KeyProjectGrant.project_id).where(KeyProjectGrant.key_id == key_id)
    ).all()
    return GrantResultOut(key_id=key_id, granted_project_ids=list(granted_ids))
