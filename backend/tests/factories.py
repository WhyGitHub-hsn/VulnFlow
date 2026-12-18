"""测试造数工厂：管理员 / 项目 / key / 授权 / 会话。

Cookie 用法：client.cookies.set("vulnflow_session", token)
"""

from datetime import timedelta

from sqlalchemy.orm import Session as DBSession

from app.core.security import (
    encrypt_key,
    generate_key_plaintext,
    hash_password,
    issue_session,
    mask_key,
    sha256_hex,
)
from app.models import (
    KEY_ACTIVE,
    PRINCIPAL_ADMIN,
    PRINCIPAL_KEY,
    PROJECT_ACTIVE,
    AdminUser,
    ApiKey,
    KeyProjectGrant,
    Project,
    ProjectCounter,
    utcnow,
)

# 002 契约演进：工单 meta 必填（FR-005）——既有用例造单统一携带
META_OK = {
    "source": "independent",
    "type": "pentest",
    "product": "ZXEDM iEMS",
    "version": "ElasticNet_UME_R32_V16.26.32.05",
    "product_ssg": "万建民10336477",
}


def create_admin(db: DBSession, username: str = "root", password: str = "pw-123456") -> AdminUser:
    admin = AdminUser(username=username, password_hash=hash_password(password))
    db.add(admin)
    db.commit()
    return admin


def create_project(db: DBSession, name: str = "演练-A", status: str = PROJECT_ACTIVE) -> Project:
    project = Project(name=name, status=status)
    db.add(project)
    db.flush()
    db.add(ProjectCounter(project_id=project.id, next_seq=1))
    db.commit()
    return project


def create_key(
    db: DBSession,
    admin: AdminUser,
    display_name: str = "张三",
    days: int = 7,
    status: str = KEY_ACTIVE,
    expires_at=None,
) -> tuple[ApiKey, str]:
    """返回 (ApiKey, 明文 key)；明文仅供测试使用。"""
    plaintext = generate_key_plaintext()
    key = ApiKey(
        display_name=display_name,
        key_hash=sha256_hex(plaintext),
        key_masked=mask_key(plaintext),
        key_encrypted=encrypt_key(plaintext),
        issued_by=admin.id,
        expires_at=expires_at or (utcnow() + timedelta(days=days)),
        status=status,
    )
    db.add(key)
    db.commit()
    return key, plaintext


def grant(db: DBSession, key: ApiKey, project: Project, admin: AdminUser | None = None) -> None:
    db.add(
        KeyProjectGrant(
            key_id=key.id,
            project_id=project.id,
            granted_by=admin.id if admin else _any_admin(db).id,
        )
    )
    db.commit()


def _any_admin(db: DBSession) -> AdminUser:
    return db.query(AdminUser).first()


def admin_session(db: DBSession, admin: AdminUser) -> str:
    return issue_session(db, principal_type=PRINCIPAL_ADMIN, admin_id=admin.id)


def key_session(db: DBSession, key: ApiKey) -> str:
    return issue_session(db, principal_type=PRINCIPAL_KEY, key_id=key.id)
