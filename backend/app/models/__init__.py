"""模型聚合：Alembic autogenerate 与全局导入入口。"""

from app.models.admin_users import AdminUser
from app.models.api_keys import KEY_ACTIVE, KEY_REVOKED, ApiKey
from app.models.base import Base, new_uuid, utcnow
from app.models.key_project_grants import KeyProjectGrant
from app.models.project_counters import ProjectCounter
from app.models.projects import PROJECT_ACTIVE, PROJECT_ARCHIVED, PROJECT_DELETED, Project
from app.models.sessions import PRINCIPAL_ADMIN, PRINCIPAL_KEY, Session
from app.models.tickets import (
    SEVERITY_CRITICAL,
    SEVERITY_HIGH,
    SEVERITY_LABELS_ZH,
    SEVERITY_LOW,
    SEVERITY_MEDIUM,
    Ticket,
)
from app.models.uploads import Upload

__all__ = [
    "AdminUser",
    "ApiKey",
    "Base",
    "KeyProjectGrant",
    "PRINCIPAL_ADMIN",
    "PRINCIPAL_KEY",
    "PROJECT_ACTIVE",
    "PROJECT_ARCHIVED",
    "PROJECT_DELETED",
    "Project",
    "SEVERITY_CRITICAL",
    "SEVERITY_HIGH",
    "SEVERITY_LABELS_ZH",
    "SEVERITY_LOW",
    "SEVERITY_MEDIUM",
    "Session",
    "Ticket",
    "Upload",
    "KEY_ACTIVE",
    "KEY_REVOKED",
    "ProjectCounter",
    "new_uuid",
    "utcnow",
]
