"""
用户反馈 API 集成测试
测试覆盖: F-01~F-07 反馈提交（正常/非法/鉴权/重复）

运行方式: pytest tests/test_feedback.py -v
"""
import json
import pytest
import pymysql
import time
import random
from config import Config


def _get_db():
    return pymysql.connect(
        host=Config.DATABASE_HOST, port=Config.DATABASE_PORT,
        user=Config.DATABASE_USER, password=Config.DATABASE_PASSWORD,
        database=Config.DATABASE_NAME, charset='utf8mb4'
    )


@pytest.fixture(scope="function")
def unique_user():
    return f"tdd_fb_{int(time.time() * 1000)}_{random.randint(0, 9999)}"


# ── F-01: diagnose 👍 ──
@pytest.mark.asyncio
async def test_feedback_diagnose_positive(client, unique_user):
    """提交 diagnose 类型 +1 反馈"""
    login_resp = await client.post("/auth/wechat-login", json={"code": f"test_{unique_user}"})
    token = login_resp.json()["data"]["token"]

    response = await client.post(
        "/resume/feedback",
        json={"feedback_type": "diagnose", "rating": 1},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["code"] == 200
    assert data["message"] == "感谢反馈"

    conn = _get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT feedback_type, rating FROM user_feedback WHERE openid=%s",
        (f"mock_openid_{unique_user}",)
    )
    row = cursor.fetchone()
    conn.close()
    assert row is not None, "DB 无反馈记录"
    assert row[0] == "diagnose", f"类型应为 diagnose，实际 {row[0]}"
    assert row[1] == 1, f"rating 应为 1，实际 {row[1]}"


# ── F-02: optimize 👎 ──
@pytest.mark.asyncio
async def test_feedback_optimize_negative(client, unique_user):
    """提交 optimize 类型 -1 反馈"""
    login_resp = await client.post("/auth/wechat-login", json={"code": f"test_{unique_user}"})
    token = login_resp.json()["data"]["token"]

    response = await client.post(
        "/resume/feedback",
        json={"feedback_type": "optimize", "rating": -1},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    assert response.json()["code"] == 200

    conn = _get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT feedback_type, rating FROM user_feedback WHERE openid=%s",
        (f"mock_openid_{unique_user}",)
    )
    row = cursor.fetchone()
    conn.close()
    assert row[0] == "optimize"
    assert row[1] == -1


# ── F-03: interview 👍 ──
@pytest.mark.asyncio
async def test_feedback_interview_positive(client, unique_user):
    """提交 interview 类型 +1 反馈"""
    login_resp = await client.post("/auth/wechat-login", json={"code": f"test_{unique_user}"})
    token = login_resp.json()["data"]["token"]

    response = await client.post(
        "/resume/feedback",
        json={"feedback_type": "interview", "rating": 1},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    assert response.json()["code"] == 200

    conn = _get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT feedback_type, rating FROM user_feedback WHERE openid=%s",
        (f"mock_openid_{unique_user}",)
    )
    row = cursor.fetchone()
    conn.close()
    assert row[0] == "interview"
    assert row[1] == 1


# ── F-04: 反馈类型非法 ──
@pytest.mark.asyncio
async def test_feedback_invalid_type(client, unique_user):
    """反馈类型非法时返回 422"""
    login_resp = await client.post("/auth/wechat-login", json={"code": f"test_{unique_user}"})
    token = login_resp.json()["data"]["token"]

    response = await client.post(
        "/resume/feedback",
        json={"feedback_type": "upload", "rating": 1},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 422


# ── F-05: 评分值非法 ──
@pytest.mark.asyncio
async def test_feedback_invalid_rating(client, unique_user):
    """rating 不是 1 或 -1 时返回 422"""
    login_resp = await client.post("/auth/wechat-login", json={"code": f"test_{unique_user}"})
    token = login_resp.json()["data"]["token"]

    response = await client.post(
        "/resume/feedback",
        json={"feedback_type": "diagnose", "rating": 0},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 422


# ── F-06: 未登录 ──
@pytest.mark.asyncio
async def test_feedback_no_token(client):
    """未登录时返回 401"""
    response = await client.post(
        "/resume/feedback",
        json={"feedback_type": "diagnose", "rating": 1}
    )
    assert response.status_code == 401
    assert "未提供认证令牌" in response.json().get("message", "")


# ── F-07: 重复反馈不限制 ──
@pytest.mark.asyncio
async def test_feedback_duplicate_allowed(client, unique_user):
    """同一用户重复提交反馈时后端不限制"""
    login_resp = await client.post("/auth/wechat-login", json={"code": f"test_{unique_user}"})
    token = login_resp.json()["data"]["token"]

    for _ in range(3):
        resp = await client.post(
            "/resume/feedback",
            json={"feedback_type": "diagnose", "rating": 1},
            headers={"Authorization": f"Bearer {token}"}
        )
        assert resp.status_code == 200

    conn = _get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT COUNT(*) FROM user_feedback WHERE openid=%s AND feedback_type='diagnose'",
        (f"mock_openid_{unique_user}",)
    )
    count = cursor.fetchone()[0]
    conn.close()
    assert count == 3, f"期望 3 条，实际 {count} 条"
