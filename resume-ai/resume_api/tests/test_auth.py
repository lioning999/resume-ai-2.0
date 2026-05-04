"""
JWT 认证 + 微信登录 TDD 集成测试
测试覆盖: 登录 → JWT签发 → 中间件拦截 → 会员信息查询

运行方式: pytest tests/test_auth.py -v
"""
import pytest
import time
import random


@pytest.fixture(scope="function")
def unique_user():
    """生成唯一测试用户名，避免跨测试冲突"""
    return f"tdd_{int(time.time() * 1000)}_{random.randint(0, 9999)}"


@pytest.mark.asyncio
async def test_01_protected_route_without_token_blocked(client):
    """RED: 无 token 访问受保护路径 → 拦截 (401)"""
    response = await client.get("/auth/info")
    assert response.status_code == 401
    assert "未提供认证令牌" in response.json().get("message", "")


@pytest.mark.asyncio
async def test_02_protected_route_with_fake_token_blocked(client):
    """RED: 假 token → JWT 验证失败 → 401"""
    response = await client.get(
        "/auth/info", headers={"Authorization": "Bearer fake_token_xyz"}
    )
    assert response.status_code == 401
    data = response.json()
    assert data["code"] == 401
    assert "认证失败" in data.get("message", "")


@pytest.mark.asyncio
async def test_03_wechat_login_new_user_returns_token(client, unique_user):
    """RED: 新用户登录 → token + is_new_user=True + 5次诊断"""
    response = await client.post(
        "/auth/wechat-login",
        json={"code": f"test_{unique_user}"},
    )
    assert response.status_code == 200
    data = response.json()

    assert data["code"] == 200
    assert "data" in data
    assert data["message"] == "登录成功"
    assert "token" in data["data"]
    assert len(data["data"]["token"]) > 50
    assert data["data"]["is_new_user"] is True
    assert data["data"]["diagnose_remain"] == 5
    assert data["data"]["optimize_remain"] == 0


@pytest.mark.asyncio
async def test_04_repeat_login_not_new_user(client, unique_user):
    """RED: 同一用户重复登录 → is_new_user=False + 次数不变"""
    # 第一次登录
    await client.post(
        "/auth/wechat-login",
        json={"code": f"test_{unique_user}"},
    )
    # 第二次登录
    response = await client.post(
        "/auth/wechat-login",
        json={"code": f"test_{unique_user}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["data"]["is_new_user"] is False
    assert data["data"]["diagnose_remain"] == 5


@pytest.mark.asyncio
async def test_05_valid_token_accesses_protected_routes(client, unique_user):
    """RED: 有效 token → 访问 /auth/info 通过"""
    login_resp = await client.post(
        "/auth/wechat-login",
        json={"code": f"test_{unique_user}"},
    )
    token = login_resp.json()["data"]["token"]

    response = await client.get(
        "/auth/info", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    assert response.json()["code"] == 200


@pytest.mark.asyncio
async def test_06_member_info_with_valid_token(client, unique_user):
    """RED: 有效 token → 查询会员信息返回完整数据"""
    login_resp = await client.post(
        "/auth/wechat-login",
        json={"code": f"test_{unique_user}"},
    )
    token = login_resp.json()["data"]["token"]

    response = await client.get(
        "/auth/info", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    data = response.json()

    assert data["code"] == 200
    assert data["message"] == "获取成功"
    member = data["data"]
    assert member["member_type"] == "free"
    assert member["diagnose_remain"] == 5
    assert member["optimize_remain"] == 0
    assert "created_at" in member


@pytest.mark.asyncio
async def test_07_different_users_have_independent_tokens(client):
    """RED: 不同用户 → token 不同"""
    ua = f"test_user_a_{int(time.time())}"
    ub = f"test_user_b_{int(time.time())}"

    resp_a = await client.post("/auth/wechat-login", json={"code": ua})
    resp_b = await client.post("/auth/wechat-login", json={"code": ub})

    token_a = resp_a.json()["data"]["token"]
    token_b = resp_b.json()["data"]["token"]
    assert token_a != token_b


@pytest.mark.asyncio
async def test_08_root_and_docs_are_public(client):
    """根路径和文档页不需要认证"""
    resp_root = await client.get("/")
    assert resp_root.status_code == 200
    assert resp_root.json()["status"] == "running"

    resp_docs = await client.get("/docs")
    assert resp_docs.status_code == 200


@pytest.mark.asyncio
async def test_09_wechat_login_standard_response_format(client, unique_user):
    """响应格式遵循标准 {code, data, message}"""
    resp = await client.post(
        "/auth/wechat-login",
        json={"code": f"test_{unique_user}_fmt"},
    )
    data = resp.json()
    assert set(data.keys()) == {"code", "data", "message"}
    assert isinstance(data["code"], int)
    assert isinstance(data["data"], dict)
    assert isinstance(data["message"], str)
