"""T010：安全件单元测试——key 格式/熵、哈希往返、会话生命周期、授权判定。"""

import hashlib
import re
from datetime import timedelta
from types import SimpleNamespace

from sqlalchemy import select

from app.core.security import (
    generate_key_plaintext,
    hash_password,
    issue_session,
    key_can_access_project,
    login_admin,
    login_key,
    resolve_session,
    revoke_current_session,
    revoke_key_sessions,
    sha256_hex,
    verify_password,
)
from app.models import ApiKey, Session as SessionModel, utcnow
from tests.factories import create_admin, create_key, create_project, grant

B62 = set("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz")


class TestKeyPlaintext:
    def test_format(self):
        key = generate_key_plaintext()
        assert key.startswith("vf_")
        assert len(key) == 35  # vf_ + 32
        assert set(key[3:]) <= B62

    def test_uniqueness_over_1000(self):
        keys = {generate_key_plaintext() for _ in range(1000)}
        assert len(keys) == 1000


class TestSha256:
    def test_known_vector(self):
        assert (
            sha256_hex("abc")
            == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        )


class TestPassword:
    def test_roundtrip(self):
        h = hash_password("s3cret-口令")
        assert h != "s3cret-口令"
        assert h.startswith("$argon2id$")
        assert verify_password(h, "s3cret-口令")

    def test_wrong_password(self):
        h = hash_password("right")
        assert not verify_password(h, "wrong")

    def test_garbage_hash(self):
        assert not verify_password("not-a-hash", "x")


class TestSessionLifecycle:
    def _request_with_cookie(self, token: str | None):
        cookies = {"vulnflow_session": token} if token else {}
        return SimpleNamespace(cookies=cookies)

    def test_issue_resolve_revoke(self, db):
        admin = create_admin(db)
        token = issue_session(db, principal_type="admin", admin_id=admin.id)
        principal = resolve_session(db, self._request_with_cookie(token))
        assert principal is not None
        assert principal.principal_type == "admin"
        assert principal.display_name == admin.username

        # 未知 token → None
        assert resolve_session(db, self._request_with_cookie("nope")) is None
        # 无 Cookie → None
        assert resolve_session(db, self._request_with_cookie(None)) is None

        revoke_current_session(db, self._request_with_cookie(token))
        assert resolve_session(db, self._request_with_cookie(token)) is None

    def test_admin_expiry(self, db):
        admin = create_admin(db)
        from datetime import datetime, timezone

        token = issue_session(
            db,
            principal_type="admin",
            admin_id=admin.id,
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
        )
        assert resolve_session(db, self._request_with_cookie(token)) is None

    def test_key_session_follows_key_state(self, db):
        admin = create_admin(db)
        key, _plain = create_key(db, admin)
        token = issue_session(db, principal_type="key", key_id=key.id)
        assert resolve_session(db, self._request_with_cookie(token)) is not None

        key.status = "revoked"
        key.revoked_at = utcnow()
        db.commit()
        assert resolve_session(db, self._request_with_cookie(token)) is None

    def test_key_session_expires_with_key(self, db):
        admin = create_admin(db)
        key, _plain = create_key(db, admin, expires_at=utcnow() - timedelta(seconds=1))
        token = issue_session(db, principal_type="key", key_id=key.id)
        assert resolve_session(db, self._request_with_cookie(token)) is None


class TestRevokeKeySessions:
    def _request_with_cookie(self, token: str | None):
        cookies = {"vulnflow_session": token} if token else {}
        return SimpleNamespace(cookies=cookies)

    def test_bulk_revoke(self, db):
        admin = create_admin(db)
        key, _plain = create_key(db, admin)
        tokens = [issue_session(db, principal_type="key", key_id=key.id) for _ in range(3)]
        revoke_key_sessions(db, key.id)
        req = self._request_with_cookie
        assert all(resolve_session(db, req(t)) is None for t in tokens)
        # 其他 key 会话不受影响
        key2, _ = create_key(db, admin)
        t2 = issue_session(db, principal_type="key", key_id=key2.id)
        assert resolve_session(db, req(t2)) is not None


class TestLogin:
    def test_login_admin(self, db):
        create_admin(db, username="boss", password="right-pw")
        assert login_admin(db, "boss", "right-pw") is not None
        assert login_admin(db, "boss", "wrong") is None
        assert login_admin(db, "ghost", "x") is None

    def test_login_key_reasons(self, db):
        """FR-016：无效/吊销/过期三类可区分。"""
        admin = create_admin(db)
        ok, plain = create_key(db, admin, days=7)
        assert login_key(db, plain) is ok
        assert login_key(db, "vf_does_not_exist_000000000000000000000000000") == "invalid"

        dead, dead_plain = create_key(db, admin, days=7, status="revoked")
        assert login_key(db, dead_plain) == "revoked"

        old, old_plain = create_key(db, admin, expires_at=utcnow() - timedelta(days=1))
        assert login_key(db, old_plain) == "expired"


class TestProjectAccess:
    def test_grant_and_status_gate(self, db):
        admin = create_admin(db)
        key, _ = create_key(db, admin)
        active = create_project(db, name="A")
        archived = create_project(db, name="B", status="archived")
        grant(db, key, active, admin)
        grant(db, key, archived, admin)

        assert key_can_access_project(db, key.id, active.id)
        assert not key_can_access_project(db, key.id, archived.id)  # 归档闸门

        other = create_project(db, name="C")
        assert not key_can_access_project(db, key.id, other.id)  # 无授权

    def test_session_records_persist_token_hash_only(self, db):
        admin = create_admin(db)
        token = issue_session(db, principal_type="admin", admin_id=admin.id)
        stored = db.scalar(select(SessionModel).where(SessionModel.admin_id == admin.id))
        assert stored.token_hash == hashlib.sha256(token.encode()).hexdigest()
        assert stored.token_hash != token
