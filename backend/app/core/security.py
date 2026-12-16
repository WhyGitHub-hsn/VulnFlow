"""安全件（T009 / research D-07）：

- 管理员口令：argon2id 慢哈希
- key 凭证：vf_<32位base62> 密码学随机；登录校验用 SHA-256 摘要，
  另存 Fernet 加密明文供管理员回查（密钥来自 KEY_ENCRYPTION_KEY 配置）
- 会话：服务端会话表，Cookie 只携带随机 token；key 会话随 key 可用性实时判定
"""

import hashlib
import secrets
import string
import uuid
from dataclasses import dataclass

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from cryptography.fernet import Fernet
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session as DBSession

from app.core.config import get_settings
from app.db import get_db
from app.models import (
    KEY_ACTIVE,
    PRINCIPAL_ADMIN,
    PRINCIPAL_KEY,
    PROJECT_ACTIVE,
    AdminUser,
    ApiKey,
    KeyProjectGrant,
    Project,
    utcnow,
)
from app.models import Session as SessionModel

_settings = get_settings()
_ph = PasswordHasher()

SESSION_COOKIE = "vulnflow_session"

# ---------------- 口令 ----------------


def hash_password(plain: str) -> str:
    return _ph.hash(plain)


def verify_password(stored_hash: str, plain: str) -> bool:
    try:
        return _ph.verify(stored_hash, plain)
    except (VerifyMismatchError, InvalidHashError):
        return False


# ---------------- key 凭证 ----------------

_B62 = string.digits + string.ascii_uppercase + string.ascii_lowercase


def generate_key_plaintext() -> str:
    """vf_ + 32 位密码学随机 base62（FR-006）。"""
    return "vf_" + "".join(secrets.choice(_B62) for _ in range(32))


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


# ---------------- 会话 ----------------


def issue_session(
    db: DBSession,
    *,
    principal_type: str,
    admin_id: uuid.UUID | None = None,
    key_id: uuid.UUID | None = None,
    expires_at=None,
) -> str:
    """签发服务端会话，返回携带在 Cookie 中的随机 token（库中只存摘要）。"""
    token = secrets.token_urlsafe(32)
    record = SessionModel(
        token_hash=sha256_hex(token),
        principal_type=principal_type,
        admin_id=admin_id,
        key_id=key_id,
        expires_at=expires_at,
    )
    db.add(record)
    db.commit()
    return token


def set_session_cookie(response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        httponly=True,
        samesite="lax",
        secure=_settings.cookie_secure,
        path="/",
    )


def clear_session_cookie(response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/")


@dataclass
class Principal:
    """当前请求身份。"""

    principal_type: str
    admin_id: uuid.UUID | None = None
    key_id: uuid.UUID | None = None
    admin: AdminUser | None = None
    key: ApiKey | None = None

    @property
    def display_name(self) -> str:
        if self.principal_type == PRINCIPAL_ADMIN:
            return self.admin.username if self.admin else "admin"
        return self.key.display_name if self.key else "tester"


def resolve_session(db: DBSession, request: Request) -> Principal | None:
    """解析 Cookie 会话为身份；无效/吊销/过期一律 None（FR-017：即时失效）。"""
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    record = db.scalar(select(SessionModel).where(SessionModel.token_hash == sha256_hex(token)))
    if record is None or record.revoked_at is not None:
        return None
    now = utcnow()

    if record.principal_type == PRINCIPAL_ADMIN:
        if record.expires_at is not None and now >= record.expires_at:
            return None
        admin = db.get(AdminUser, record.admin_id)
        if admin is None or not admin.is_active:
            return None
        return Principal(PRINCIPAL_ADMIN, admin_id=record.admin_id, admin=admin)

    if record.principal_type == PRINCIPAL_KEY:
        key = db.get(ApiKey, record.key_id)
        if (
            key is None
            or key.status != KEY_ACTIVE
            or key.deleted_at is not None
            or now >= key.expires_at
        ):
            return None
        return Principal(PRINCIPAL_KEY, key_id=record.key_id, key=key)

    return None


def revoke_current_session(db: DBSession, request: Request) -> None:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return
    record = db.scalar(select(SessionModel).where(SessionModel.token_hash == sha256_hex(token)))
    if record is not None and record.revoked_at is None:
        record.revoked_at = utcnow()
        db.commit()


def revoke_key_sessions(db: DBSession, key_id: uuid.UUID) -> None:
    """吊销某 key 的全部会话（key 吊销/停用时调用）。"""
    now = utcnow()
    records = db.scalars(
        select(SessionModel).where(
            SessionModel.key_id == key_id, SessionModel.revoked_at.is_(None)
        )
    ).all()
    for r in records:
        r.revoked_at = now
    db.commit()


# ---------------- 登录 ----------------


def login_admin(db: DBSession, username: str, password: str) -> AdminUser | None:
    admin = db.scalar(select(AdminUser).where(AdminUser.username == username))
    if admin is None or not admin.is_active:
        return None
    if not verify_password(admin.password_hash, password):
        return None
    return admin


def login_key(db: DBSession, plaintext: str) -> ApiKey | str:
    """key 登录（FR-016）。成功返回 ApiKey，失败返回错误码：invalid/revoked/expired。"""
    key = db.scalar(select(ApiKey).where(ApiKey.key_hash == sha256_hex(plaintext)))
    if key is None:
        return "invalid"
    if key.status != KEY_ACTIVE:
        return "revoked"
    if utcnow() >= key.expires_at:
        return "expired"
    return key


# ---------------- 授权辅助 ----------------


def mask_key(plaintext: str) -> str:
    """脱敏标识：保留前 7 位（vf_ + 4 位）与末 4 位，中段打码。例：vf_9ITL****ab3x。"""
    if len(plaintext) <= 11:
        return "vf_****"
    return f"{plaintext[:7]}****{plaintext[-4:]}"


def _key_fernet() -> Fernet:
    """由部署配置的 key_encryption_key 派生 Fernet 实例（SHA-256 → urlsafe b64）。"""
    import base64

    from app.core.config import get_settings

    secret = get_settings().key_encryption_key.encode()
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(secret).digest()))


def encrypt_key(plaintext: str) -> str:
    """key 明文加密入库（可回查）；密钥由 KEY_ENCRYPTION_KEY 配置。"""
    return _key_fernet().encrypt(plaintext.encode()).decode()


def decrypt_key(token: str) -> str | None:
    """解密 key 明文；密文损坏或加密密钥已变更时返回 None。"""
    import binascii

    from cryptography.fernet import InvalidToken

    try:
        return _key_fernet().decrypt(token.encode()).decode()
    except (InvalidToken, binascii.Error, UnicodeDecodeError):
        return None


def key_can_access_project(db: DBSession, key_id: uuid.UUID, project_id: uuid.UUID) -> bool:
    """有效授权 = 授权行存在 && 项目 active（data-model 派生规则）。"""
    grant = db.scalar(
        select(KeyProjectGrant).where(
            KeyProjectGrant.key_id == key_id, KeyProjectGrant.project_id == project_id
        )
    )
    if grant is None:
        return False
    project = db.get(Project, project_id)
    return project is not None and project.status == PROJECT_ACTIVE


def key_grant_level(db: DBSession, key_id: uuid.UUID, project_id: uuid.UUID) -> str | None:
    """key 在项目内的操作授权级别；无有效授权（无行或项目非 active）返回 None。"""
    grant = db.scalar(
        select(KeyProjectGrant).where(
            KeyProjectGrant.key_id == key_id, KeyProjectGrant.project_id == project_id
        )
    )
    if grant is None:
        return None
    project = db.get(Project, project_id)
    if project is None or project.status != PROJECT_ACTIVE:
        return None
    return grant.operation_level


# ---------------- FastAPI 依赖 ----------------

_UNAUTHED = HTTPException(status_code=401, detail="未登录或会话已失效")


def get_current_principal(request: Request, db: DBSession = Depends(get_db)) -> Principal:
    principal = resolve_session(db, request)
    if principal is None:
        raise _UNAUTHED
    return principal


def get_current_admin(principal: Principal = Depends(get_current_principal)) -> Principal:
    if principal.principal_type != PRINCIPAL_ADMIN:
        raise HTTPException(status_code=403, detail="仅管理员可操作")
    return principal


def get_current_key(principal: Principal = Depends(get_current_principal)) -> Principal:
    if principal.principal_type != PRINCIPAL_KEY:
        raise HTTPException(status_code=403, detail="仅测试人员可操作")
    return principal
