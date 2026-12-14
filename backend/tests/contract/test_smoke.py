"""T012 冒烟：/api 健康探活 + OpenAPI 可达。

SPA 静态托管在无构建产物时不挂载（create_app 条件分支），
SPA fallback 属 polish 阶段 T043 端到端验证范围。
"""

import pytest

pytestmark = pytest.mark.asyncio


async def test_health(client):
    resp = await client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


async def test_openapi_reachable(client):
    resp = await client.get("/api/openapi.json")
    assert resp.status_code == 200
    assert "VulnFlow" in resp.json()["info"]["title"]
