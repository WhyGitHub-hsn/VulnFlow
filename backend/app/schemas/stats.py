"""汇总看板 schema（GET /api/admin/stats）。"""

import uuid
from datetime import datetime

from pydantic import BaseModel


class OverviewOut(BaseModel):
    projects_total: int  # 未删除项目数
    projects_active: int
    tickets_total: int  # 当前项目筛选下全部时间工单数
    tickets_in_range: int  # 项目+时间筛选范围内
    today_count: int  # 项目筛选下今日（本地时区）新增
    active_keys: int  # 全局有效（未吊销未过期）key 数
    testers_total: int  # 范围内提交过的测试人员数
    avg_score: float | None  # 范围内平均 CVSS
    max_score: float | None
    critical_high_count: int  # 范围内 严重+高危


class SeverityCountsOut(BaseModel):
    low: int = 0
    medium: int = 0
    high: int = 0
    critical: int = 0
    total: int = 0


class TrendPointOut(BaseModel):
    date: str  # 本地时区 MM-DD
    count: int
    low: int = 0
    medium: int = 0
    high: int = 0
    critical: int = 0


class TopTargetOut(BaseModel):
    target: str
    count: int
    max_score: float


class ProjectStatsOut(BaseModel):
    id: uuid.UUID
    name: str
    status: str
    ticket_count: int
    low: int = 0
    medium: int = 0
    high: int = 0
    critical: int = 0
    today_count: int = 0
    last_ticket_at: datetime | None = None


class RecentTicketOut(BaseModel):
    id: uuid.UUID
    seq_label: str
    title: str
    severity: str
    cvss_score: float
    project_name: str
    submitter: str
    created_at: datetime


class StatsOut(BaseModel):
    scope: str  # "global" | "project"
    project_id: uuid.UUID | None
    project_name: str | None
    days: int
    overview: OverviewOut
    severity: SeverityCountsOut
    trend: list[TrendPointOut]
    top_targets: list[TopTargetOut]
    projects: list[ProjectStatsOut]
    recent_tickets: list[RecentTicketOut]
