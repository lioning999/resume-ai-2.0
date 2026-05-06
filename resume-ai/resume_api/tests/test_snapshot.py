"""
简历快照落库 集成测试
测试覆盖: S-01 诊断后自动落库 / S-02 第二次诊断新增一条 / S-03 resume_text一致性

运行方式: pytest tests/test_snapshot.py -v
"""
import json
import pytest
import time
import random
from unittest.mock import patch


@pytest.fixture(scope="function")
def unique_user():
    return f"tdd_snap_{int(time.time() * 1000)}_{random.randint(0, 9999)}"


# ── Mock AI 诊断返回 ──
_MOCK_DIAGNOSE_RESULT = {
    "matching_keywords": ["Spring Boot", "MySQL", "Redis", "Java"],
    "missing_keywords": ["微服务", "消息队列"],
    "dimensions": [
        {"name": "技术栈", "score": 8, "description": "基础扎实"},
        {"name": "项目经验", "score": 7, "description": "有实战经验"},
    ],
    "overall": "整体表现良好，技术栈匹配度高，建议补充微服务相关经验。",
    "summary": "该候选人在Java后端技术栈方面有较扎实的基础和一定的项目经验。"
}


async def _mock_diagnose_resume(self, job_description, resume_text):
    """Mock QwenService.diagnose_resume"""
    return _MOCK_DIAGNOSE_RESULT


# ── S-01: 诊断后自动落库 ──
@pytest.mark.asyncio
async def test_diagnose_creates_snapshot(client, unique_user):
    """诊断完成后自动写入一条快照记录"""
    import pymysql
    from config import Config

    login_resp = await client.post("/auth/wechat-login", json={"code": f"test_{unique_user}"})
    assert login_resp.status_code == 200
    token = login_resp.json()["data"]["token"]

    resume_text = (
        "张三，XX大学计算机科学与技术专业应届毕业生。"
        "熟练掌握Java、Spring Boot、MyBatis、MySQL、Redis等后端技术栈。"
        "项目经验：独立完成校园招聘平台，使用Spring Boot + MyBatis构建后端，"
        "Redis做请求队列优化简历投递接口，将响应时间从2秒降低到200毫秒，"
        "支撑了500+用户的并发访问。前端使用Vue.js + Element UI。"
        "实习经历：在XX科技公司参与电商系统开发，负责订单模块。"
    )
    jd = "Java开发工程师岗位，负责后端服务开发与维护。要求熟悉Spring Boot、MySQL、Redis。"

    with patch(
        "services.resume.QwenService.diagnose_resume",
        new=_mock_diagnose_resume
    ):
        response = await client.post(
            "/resume/diagnose",
            json={"resume_text": resume_text, "job_description": jd},
            headers={"Authorization": f"Bearer {token}"}
        )

    assert response.status_code == 200
    data = response.json()
    assert data["code"] == 200

    # 验证数据库中有对应快照
    conn = pymysql.connect(
        host=Config.DATABASE_HOST, port=Config.DATABASE_PORT,
        user=Config.DATABASE_USER, password=Config.DATABASE_PASSWORD,
        database=Config.DATABASE_NAME, charset='utf8mb4'
    )
    cursor = conn.cursor()
    cursor.execute(
        "SELECT resume_text, job_description, diagnose_result FROM resume_snapshots WHERE openid=%s ORDER BY id DESC LIMIT 1",
        (f"mock_openid_{unique_user}",)
    )
    row = cursor.fetchone()
    conn.close()

    assert row is not None, "快照记录不存在"
    assert len(row[0]) > 0, "resume_text 为空"
    assert jd in row[1], f"job_description 不匹配: {row[1]}"
    dr = json.loads(row[2])
    assert dr["overall"] == _MOCK_DIAGNOSE_RESULT["overall"], "diagnose_result 内容不匹配"


# ── S-02: 第二次诊断新增一条记录 ──
@pytest.mark.asyncio
async def test_second_diagnose_inserts_new_record(client, unique_user):
    """同一用户第二次诊断后，快照为新增记录而非覆盖"""
    import pymysql
    from config import Config

    login_resp = await client.post("/auth/wechat-login", json={"code": f"test_{unique_user}"})
    assert login_resp.status_code == 200
    token = login_resp.json()["data"]["token"]

    resume_text = (
        "李四，XX大学软件工程专业。"
        "熟练掌握Java、Spring Cloud、MySQL、Redis、RabbitMQ等技术栈。"
        "项目经验：参与分布式电商平台开发，负责订单和支付模块，"
        "使用RabbitMQ处理异步消息，Redis缓存商品信息。"
    )
    jd1 = "Java后端开发，负责微服务架构设计与实现。"
    jd2 = "高级Java工程师，负责高并发系统设计与优化。"

    mock_result2 = dict(_MOCK_DIAGNOSE_RESULT)
    mock_result2["overall"] = "针对高级岗位的评估"
    mock_result2["summary"] = "该候选人在分布式系统方面有经验。"

    with patch(
        "services.resume.QwenService.diagnose_resume",
        new=_mock_diagnose_resume
    ):
        # 第一次诊断
        resp1 = await client.post(
            "/resume/diagnose",
            json={"resume_text": resume_text, "job_description": jd1},
            headers={"Authorization": f"Bearer {token}"}
        )
        assert resp1.status_code == 200

        # 第二次诊断（不同 JD）
        resp2 = await client.post(
            "/resume/diagnose",
            json={"resume_text": resume_text, "job_description": jd2},
            headers={"Authorization": f"Bearer {token}"}
        )
        assert resp2.status_code == 200

    # 验证数据库中有 2 条记录
    conn = pymysql.connect(
        host=Config.DATABASE_HOST, port=Config.DATABASE_PORT,
        user=Config.DATABASE_USER, password=Config.DATABASE_PASSWORD,
        database=Config.DATABASE_NAME, charset='utf8mb4'
    )
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, job_description FROM resume_snapshots WHERE openid=%s ORDER BY id",
        (f"mock_openid_{unique_user}",)
    )
    rows = cursor.fetchall()
    conn.close()

    assert len(rows) == 2, f"期望 2 条记录，实际 {len(rows)} 条"
    assert rows[0][1] == jd1, f"第一条记录 JD 不匹配: {rows[0][1]}"
    assert rows[1][1] == jd2, f"第二条记录 JD 不匹配: {rows[1][1]}"


# ── S-03: resume_text 为清洗后内容 ──
@pytest.mark.asyncio
async def test_snapshot_resume_text_cleaned(client, unique_user):
    """库中 resume_text 是清洗后的内容（清洗逻辑由 file_utils 保证，本测试验证字段正确写入）"""
    import pymysql
    from config import Config

    login_resp = await client.post("/auth/wechat-login", json={"code": f"test_{unique_user}"})
    assert login_resp.status_code == 200
    token = login_resp.json()["data"]["token"]

    resume_text = (
        "王五，XX大学计算机专业。"
        "熟练掌握Java、Spring Boot、MySQL、Redis。"
        "项目经验：独立完成在线考试系统。"
    )
    jd = "Java开发工程师。"

    with patch(
        "services.resume.QwenService.diagnose_resume",
        new=_mock_diagnose_resume
    ):
        response = await client.post(
            "/resume/diagnose",
            json={"resume_text": resume_text, "job_description": jd},
            headers={"Authorization": f"Bearer {token}"}
        )
    assert response.status_code == 200

    conn = pymysql.connect(
        host=Config.DATABASE_HOST, port=Config.DATABASE_PORT,
        user=Config.DATABASE_USER, password=Config.DATABASE_PASSWORD,
        database=Config.DATABASE_NAME, charset='utf8mb4'
    )
    cursor = conn.cursor()
    cursor.execute(
        "SELECT resume_text FROM resume_snapshots WHERE openid=%s ORDER BY id DESC LIMIT 1",
        (f"mock_openid_{unique_user}",)
    )
    row = cursor.fetchone()
    conn.close()

    assert row is not None, "快照不存在"
    # resume_text 应等于传入的清洗后文本（不含原始文件格式信息）
    assert row[0] == resume_text, f"resume_text 不一致\n传入: {resume_text[:50]}...\n库中: {row[0][:50]}..."
