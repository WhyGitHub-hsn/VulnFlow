"""模型聚合：Alembic autogenerate 与全局导入入口。"""

from app.models.admin_users import AdminUser
from app.models.api_keys import KEY_ACTIVE, KEY_REVOKED, ApiKey
from app.models.base import Base, new_uuid, utcnow
from app.models.key_project_grants import (
    OP_EDIT,
    OP_EDIT_DELETE,
    OP_VIEW,
    OPERATION_LEVELS,
    KeyProjectGrant,
)
from app.models.project_counters import ProjectCounter
from app.models.projects import PROJECT_ACTIVE, PROJECT_ARCHIVED, PROJECT_DELETED, Project
from app.models.sessions import PRINCIPAL_ADMIN, PRINCIPAL_KEY, Session
from app.models.templates import SCOPE_PERSONAL, SCOPE_PROJECT, Template
from app.models.tickets import (
    META_PRODUCT_MAX,
    META_PRODUCT_SSG_MAX,
    META_SOURCE_INDEPENDENT,
    META_SOURCE_LABELS_ZH,
    META_SOURCES,
    META_TYPE_ASSESSMENT,
    META_TYPE_LABELS_ZH,
    META_TYPE_PENTEST,
    META_TYPES,
    META_VERSION_MAX,
    SEVERITY_CRITICAL,
    SEVERITY_HIGH,
    SEVERITY_LABELS_ZH,
    SEVERITY_LOW,
    SEVERITY_MEDIUM,
    Ticket,
)
from app.models.uploads import Upload

__all__ = [
    "KEY_ACTIVE",
    "KEY_REVOKED",
    "META_PRODUCT_MAX",
    "META_PRODUCT_SSG_MAX",
    "META_SOURCES",
    "META_SOURCE_INDEPENDENT",
    "META_SOURCE_LABELS_ZH",
    "META_TYPES",
    "META_TYPE_ASSESSMENT",
    "META_TYPE_LABELS_ZH",
    "META_TYPE_PENTEST",
    "META_VERSION_MAX",
    "OPERATION_LEVELS",
    "OP_EDIT",
    "OP_EDIT_DELETE",
    "OP_VIEW",
    "PRINCIPAL_ADMIN",
    "PRINCIPAL_KEY",
    "PROJECT_ACTIVE",
    "PROJECT_ARCHIVED",
    "PROJECT_DELETED",
    "SCOPE_PERSONAL",
    "SCOPE_PROJECT",
    "SEVERITY_CRITICAL",
    "SEVERITY_HIGH",
    "SEVERITY_LABELS_ZH",
    "SEVERITY_LOW",
    "SEVERITY_MEDIUM",
    "AdminUser",
    "ApiKey",
    "Base",
    "KeyProjectGrant",
    "Project",
    "ProjectCounter",
    "Session",
    "Template",
    "Ticket",
    "Upload",
    "new_uuid",
    "utcnow",
]
