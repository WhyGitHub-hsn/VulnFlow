"""汇总看板统计（管理员与测试人员双视图）。

- GET /api/admin/stats：管理员——全局或指定项目（scope=global/project）
- GET /api/stats：测试人员——严格限定为本 key 提交的工单、本 key 被授权的
  进行中项目（隔离约束：测试人员永不可见他人数据）
- 时间筛选 days：1=今天、3=最近3天、7=最近一周（按本地时区自然日）、0=全部
- trend 固定展示近 14 天（按项目筛选），窗口在前端标题声明
"""

import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session as DBSession

from app.core.security import (
    Principal,
    get_current_admin,
    get_current_key,
    key_grant_level,
)
from app.db import get_db
from app.models import (
    KEY_ACTIVE,
    KEY_REVOKED,
    PROJECT_ACTIVE,
    PROJECT_DELETED,
    ApiKey,
    KeyProjectGrant,
    Project,
    Ticket,
    utcnow,
)
from app.schemas.stats import (
    OverviewOut,
    ProjectStatsOut,
    RecentTicketOut,
    SeverityCountsOut,
    StatsOut,
    TopTargetOut,
    TrendPointOut,
)

admin_router = APIRouter()
key_router = APIRouter()

TREND_DAYS = 14
SEVERITIES = ("low", "medium", "high", "critical")


def _local_today_midnight() -> datetime:
    return datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)


def _range_start(days: int) -> datetime | None:
    """自然日窗口：1=今天零点起，3/7=含今天在内的最近 N 天零点起；0=不限。"""
    if days <= 0:
        return None
    return _local_today_midnight() - timedelta(days=days - 1)


def _ticket_conds(
    project: Project | None,
    range_start: datetime | None,
    key_id: uuid.UUID | None = None,
    with_time: bool = True,
) -> list:
    """工单聚合过滤：项目范围 + 本人范围（key 视图）+ 时间范围。

    全局口径排除已删除项目的工单（与“删除项目及其入口”一致）。
    """
    conds = []
    if project is not None:
        conds.append(Ticket.project_id == project.id)
    elif key_id is None:
        conds.append(
            Ticket.project_id.in_(select(Project.id).where(Project.status != PROJECT_DELETED))
        )
    if key_id is not None:
        conds.append(Ticket.created_by_key_id == key_id)
    if with_time and range_start is not None:
        conds.append(Ticket.created_at >= range_start)
    return conds


def _collect(
    db: DBSession,
    *,
    key_id: uuid.UUID | None,
    project: Project | None,
    days: int,
    principal_key_id: uuid.UUID | None = None,
) -> StatsOut:
    range_start = _range_start(days)
    midnight = _local_today_midnight()

    # 项目筛选条件（不含时间）；范围条件（项目+时间+可选本人）
    project_conds = _ticket_conds(project, None, key_id=key_id, with_time=False)
    range_conds = _ticket_conds(project, range_start, key_id=key_id)

    # ---- 可见项目集合 ----
    project_visible = Project.status != PROJECT_DELETED
    project_query = select(Project).where(project_visible)
    if key_id is not None:
        project_query = project_query.join(
            KeyProjectGrant, KeyProjectGrant.project_id == Project.id
        ).where(KeyProjectGrant.key_id == key_id)
    projects = db.execute(project_query.order_by(Project.created_at)).scalars().all()
    project_ids = [p.id for p in projects]

    # ---- 项目维度统计（工单聚合按 key 视图过滤） ----
    sev_rows = db.execute(
        select(Ticket.project_id, Ticket.severity, func.count())
        .where(Ticket.project_id.in_(project_ids), *project_conds[1:])
        .group_by(Ticket.project_id, Ticket.severity)
    ).all()
    sev_by_project: dict[uuid.UUID, dict[str, int]] = {}
    for pid, sev, cnt in sev_rows:
        sev_by_project.setdefault(pid, {})[sev] = cnt
    total_by_project = dict(
        db.execute(
            select(Ticket.project_id, func.count())
            .where(Ticket.project_id.in_(project_ids), *project_conds[1:])
            .group_by(Ticket.project_id)
        ).all()
    )
    today_by_project = dict(
        db.execute(
            select(Ticket.project_id, func.count())
            .where(
                Ticket.project_id.in_(project_ids),
                *project_conds[1:],
                Ticket.created_at >= midnight,
            )
            .group_by(Ticket.project_id)
        ).all()
    )
    last_by_project = dict(
        db.execute(
            select(Ticket.project_id, func.max(Ticket.created_at))
            .where(Ticket.project_id.in_(project_ids), *project_conds[1:])
            .group_by(Ticket.project_id)
        ).all()
    )
    project_stats = [
        ProjectStatsOut(
            id=p.id,
            name=p.name,
            status=p.status,
            ticket_count=total_by_project.get(p.id, 0),
            low=sev_by_project.get(p.id, {}).get("low", 0),
            medium=sev_by_project.get(p.id, {}).get("medium", 0),
            high=sev_by_project.get(p.id, {}).get("high", 0),
            critical=sev_by_project.get(p.id, {}).get("critical", 0),
            today_count=today_by_project.get(p.id, 0),
            last_ticket_at=last_by_project.get(p.id),
        )
        for p in projects
    ]

    # ---- 范围内聚合（严重度 / 指标） ----
    sev_map = dict(
        db.execute(
            select(Ticket.severity, func.count()).where(*range_conds).group_by(Ticket.severity)
        ).all()
    )
    severity = SeverityCountsOut(
        low=sev_map.get("low", 0),
        medium=sev_map.get("medium", 0),
        high=sev_map.get("high", 0),
        critical=sev_map.get("critical", 0),
        total=sum(sev_map.values()),
    )

    tickets_total = (
        db.scalar(select(func.count()).select_from(Ticket).where(*project_conds)) or 0
    )
    tickets_in_range = (
        db.scalar(select(func.count()).select_from(Ticket).where(*range_conds)) or 0
    )
    today_count = (
        db.scalar(
            select(func.count())
            .select_from(Ticket)
            .where(*project_conds, Ticket.created_at >= midnight)
        )
        or 0
    )
    testers_total = (
        db.scalar(
            select(func.count(func.distinct(Ticket.created_by_key_id))).where(*range_conds)
        )
        or 0
    )
    avg_score = db.scalar(select(func.avg(Ticket.cvss_score)).where(*range_conds))
    max_score = db.scalar(select(func.max(Ticket.cvss_score)).where(*range_conds))
    critical_high = (
        db.scalar(
            select(func.count())
            .select_from(Ticket)
            .where(*range_conds, Ticket.severity.in_(["critical", "high"]))
        )
        or 0
    )
    active_keys = (
        db.scalar(
            select(func.count())
            .select_from(ApiKey)
            .where(ApiKey.status == KEY_ACTIVE, ApiKey.expires_at > utcnow())
        )
        or 0
    )

    overview = OverviewOut(
        projects_total=len(project_stats),
        projects_active=sum(1 for p in project_stats if p.status == PROJECT_ACTIVE),
        tickets_total=tickets_total,
        tickets_in_range=tickets_in_range,
        today_count=today_count,
        active_keys=active_keys,
        testers_total=testers_total,
        avg_score=round(float(avg_score), 1) if avg_score is not None else None,
        max_score=float(max_score) if max_score is not None else None,
        critical_high_count=critical_high,
    )

    # ---- 近 14 天趋势（固定窗口） ----
    trend_start = midnight - timedelta(days=TREND_DAYS - 1)
    trend_conds = list(project_conds) + [Ticket.created_at >= trend_start]
    buckets: dict[str, TrendPointOut] = {}
    for i in range(TREND_DAYS):
        key = (trend_start + timedelta(days=i)).date().strftime("%m-%d")
        buckets[key] = TrendPointOut(date=key, count=0)
    for created_at, sev in db.execute(
        select(Ticket.created_at, Ticket.severity).where(*trend_conds)
    ):
        point = buckets.get(created_at.astimezone().strftime("%m-%d"))
        if point is not None:
            point.count += 1
            setattr(point, sev, getattr(point, sev) + 1)
    trend = list(buckets.values())

    # ---- Top 被测目标（范围内） ----
    top_targets = [
        TopTargetOut(target=target, count=cnt, max_score=float(max_s))
        for target, cnt, max_s in db.execute(
            select(Ticket.target, func.count(), func.max(Ticket.cvss_score))
            .where(*range_conds, Ticket.target.is_not(None), Ticket.target != "")
            .group_by(Ticket.target)
            .order_by(func.count().desc())
            .limit(5)
        )
    ]

    # ---- 最近工单（范围内 10 条） ----
    recent_query = (
        select(Ticket, Project.name, ApiKey.display_name)
        .join(Project, Project.id == Ticket.project_id)
        .join(ApiKey, ApiKey.id == Ticket.created_by_key_id)
        .where(
            Project.status != PROJECT_DELETED,
            ApiKey.status != KEY_REVOKED,
            *range_conds,
        )
        .order_by(Ticket.created_at.desc())
        .limit(10)
    )
    if project:
        recent_query = recent_query.where(Ticket.project_id == project.id)
    recent = [
        RecentTicketOut(
            id=t.id,
            seq_label=t.seq_label,
            title=t.title,
            severity=t.severity,
            cvss_score=float(t.cvss_score),
            project_name=pname,
            submitter=submitter,
            created_at=t.created_at,
        )
        for t, pname, submitter in db.execute(recent_query)
    ]

    return StatsOut(
        scope="project" if project else ("mine" if key_id else "global"),
        project_id=project.id if project else None,
        project_name=project.name if project else None,
        days=days,
        overview=overview,
        severity=severity,
        trend=trend,
        top_targets=top_targets,
        projects=project_stats,
        recent_tickets=recent,
    )


@admin_router.get("/stats", response_model=StatsOut)
def admin_stats(
    project_id: uuid.UUID | None = Query(default=None),
    days: int = Query(default=0, ge=0, le=365),
    _: Principal = Depends(get_current_admin),
    db: DBSession = Depends(get_db),
) -> StatsOut:
    project: Project | None = None
    if project_id is not None:
        project = db.get(Project, project_id)
        if project is None or project.status == PROJECT_DELETED:
            raise HTTPException(status_code=404, detail="项目不存在")
    return _collect(db, key_id=None, project=project, days=days)


@key_router.get("/stats", response_model=StatsOut)
def key_stats(
    project_id: uuid.UUID | None = Query(default=None),
    days: int = Query(default=0, ge=0, le=365),
    principal: Principal = Depends(get_current_key),
    db: DBSession = Depends(get_db),
) -> StatsOut:
    """测试人员视图：仅本 key 提交的工单、本 key 被授权的进行中项目。"""
    project: Project | None = None
    if project_id is not None:
        if key_grant_level(db, principal.key_id, project_id) is None:
            raise HTTPException(status_code=403, detail="无权访问该项目")
        project = db.get(Project, project_id)
        if project is None or project.status != PROJECT_ACTIVE:
            raise HTTPException(status_code=404, detail="项目不存在")
    return _collect(db, key_id=principal.key_id, project=project, days=days)
