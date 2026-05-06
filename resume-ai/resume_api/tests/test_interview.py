"""
AI 面试题生成 集成测试
测试覆盖: JWT认证 → 参数校验 → AI生成(SSE流式)

运行方式: pytest tests/test_interview.py -v
"""
import json
import pytest
import time
import random
from unittest.mock import patch


@pytest.fixture(scope="function")
def unique_user():
    return f"tdd_interview_{int(time.time() * 1000)}_{random.randint(0, 9999)}"


# ── Mock AI 流式响应 ──

_MOCK_QUESTIONS_JSON = json.dumps([
    {
        "q": "请做一个简单的自我介绍",
        "intent": "考察表达能力、逻辑性和与岗位的匹配度",
        "difficulty": "必问",
        "difficultyClass": "must",
        "hint": "控制在1-2分钟，按教育背景→技术栈→项目经历→求职动机结构展开",
        "reference": "面试官好，我是张三，XX大学计算机专业应届毕业生。在校期间主要使用Java技术栈，熟练掌握Spring Boot、MyBatis、MySQL和Redis。独立完成校园招聘平台项目，使用Redis队列优化简历投递接口，响应时间从2秒降到200毫秒。"
    },
    {
        "q": "你在项目中遇到的最大技术挑战是什么？",
        "intent": "深挖项目真实性和解决问题的能力",
        "difficulty": "高频",
        "difficultyClass": "high",
        "hint": "用STAR框架回答，重点说Redis并发优化那个亮点",
        "reference": "我在做校园招聘平台时，最大的挑战是高峰期简历投递的并发处理。使用Redis做请求队列+异步消费，响应时间从2秒降到200毫秒，支撑500+并发。"
    },
    {
        "q": "说说你对Spring框架的理解",
        "intent": "考察Java基础知识的扎实程度",
        "difficulty": "基础",
        "difficultyClass": "base",
        "hint": "从IOC、AOP两个核心概念切入，结合项目实际使用场景",
        "reference": "Spring的核心是IOC和AOP。IOC把对象的创建和管理交给Spring容器。AOP用于统一的接口日志记录和异常处理。Spring Boot自动配置简化了项目搭建。"
    },
    {
        "q": "MySQL索引的原理是什么？",
        "intent": "考察数据库基础知识和实际经验",
        "difficulty": "基础",
        "difficultyClass": "base",
        "hint": "先讲B+树结构，再说最左前缀原则和索引失效场景",
        "reference": "MySQL索引底层用B+树，数据只存叶子节点。常见索引失效：函数运算、LIKE左模糊、违反最左前缀、OR非索引列、隐式类型转换。项目中对接建立联合索引优化查询。"
    },
    {
        "q": "你为什么选择我们公司？",
        "intent": "考察求职动机、对公司的了解程度",
        "difficulty": "高频",
        "difficultyClass": "high",
        "hint": "说出具体的业务方向和技术挑战，结合职业规划",
        "reference": "我关注贵司有三个原因：业务规模和行业地位好，技术方向有挑战，有完善的新人培养机制。"
    },
    {
        "q": "你未来的职业规划是什么？",
        "intent": "考察稳定性和成长潜力",
        "difficulty": "高频",
        "difficultyClass": "high",
        "hint": "分短期1年和中期3年说，要具体不空洞",
        "reference": "短期一年内快速融入团队，打牢Java基础。中期三年内成为团队在某个技术方向的骨干，能独立提供技术方案。"
    }
], ensure_ascii=False)


async def _mock_ai_stream_generator(job_description, resume_text):
    """Mock QwenService.generate_interview_questions — 返回模拟AI流"""
    async def _stream():
        yield _MOCK_QUESTIONS_JSON
    return _stream()


# ── I-04: 未登录拦截 ──
@pytest.mark.asyncio
async def test_interview_no_token_blocked(client):
    response = await client.post("/resume/interview-questions", json={
        "resume_text": "张三，XX大学计算机专业，掌握Java/Spring Boot/MySQL/Redis，独立完成校园招聘平台项目，使用Redis队列优化简历投递接口，响应时间从2秒降到200毫秒。",
        "job_description": "Java开发工程师，负责后端服务开发与维护"
    })
    assert response.status_code == 401
    assert "未提供认证令牌" in response.json().get("message", "")


# ── I-05: 假 token 拦截 ──
@pytest.mark.asyncio
async def test_interview_fake_token_blocked(client):
    response = await client.post(
        "/resume/interview-questions",
        json={
            "resume_text": "张三，XX大学计算机专业，掌握Java/Spring Boot/MySQL/Redis。",
            "job_description": "Java开发工程师"
        },
        headers={"Authorization": "Bearer fake_token_xyz"}
    )
    assert response.status_code == 401
    data = response.json()
    assert data["code"] == 401


# ── I-02: resume_text 过短（<100字） ──
@pytest.mark.asyncio
async def test_interview_resume_too_short(client, unique_user):
    # 登录获取 token
    login_resp = await client.post("/auth/wechat-login", json={"code": f"test_{unique_user}"})
    token = login_resp.json()["data"]["token"]

    response = await client.post(
        "/resume/interview-questions",
        json={
            "resume_text": "太短",
            "job_description": "Java开发工程师，负责后端服务开发与维护"
        },
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 422


# ── I-03: job_description 过短（<20字） ──
@pytest.mark.asyncio
async def test_interview_jd_too_short(client, unique_user):
    login_resp = await client.post("/auth/wechat-login", json={"code": f"test_{unique_user}"})
    token = login_resp.json()["data"]["token"]

    resume = "张三，XX大学计算机专业，熟练掌握Java、Spring Boot、MyBatis、MySQL、Redis。独立完成校园招聘平台项目，负责全栈开发，使用Redis队列优化简历投递接口，响应时间从2秒降到200毫秒，支撑500+用户并发。"

    response = await client.post(
        "/resume/interview-questions",
        json={"resume_text": resume, "job_description": "太短"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 422


# ── I-01 / I-06: 正常流程（Mock AI 验证 SSE 流式解析 + 结构校验） ──
@pytest.mark.asyncio
async def test_interview_success_structure(client, unique_user):
    login_resp = await client.post("/auth/wechat-login", json={"code": f"test_{unique_user}"})
    token = login_resp.json()["data"]["token"]

    resume = (
        "张三，XX大学计算机科学与技术专业应届毕业生。"
        "熟练掌握Java、Spring Boot、MyBatis、MySQL、Redis等后端技术栈。"
        "项目经验：独立完成校园招聘平台，使用Spring Boot + MyBatis构建后端，"
        "Redis做请求队列优化简历投递接口，将响应时间从2秒降低到200毫秒，"
        "支撑了500+用户的并发访问。前端使用Vue.js + Element UI。"
        "实习经历：在XX科技公司参与电商系统开发，负责订单模块。"
    )
    jd = (
        "Java开发工程师岗位，负责后端服务开发与维护。"
        "要求熟悉Spring Boot、MySQL、Redis，有高并发项目经验优先。"
    )

    with patch(
        "services.resume.QwenService.generate_interview_questions",
        side_effect=_mock_ai_stream_generator
    ):
        response = await client.post(
            "/resume/interview-questions",
            json={"resume_text": resume, "job_description": jd},
            headers={"Authorization": f"Bearer {token}"}
        )

    assert response.status_code == 200

    # Parse SSE stream
    questions = []
    async for line in response.aiter_lines():
        if line.startswith('data: '):
            data_str = line[6:]
            if not data_str:
                continue
            try:
                obj = json.loads(data_str)
                if 'q' in obj:
                    questions.append(obj)
            except Exception:
                continue

    assert len(questions) > 0, f"No questions received in SSE stream, got {len(questions)}"
    assert len(questions) == 6, f"Expected 6 questions, got {len(questions)}"

    required_fields = ["q", "intent", "difficulty", "difficultyClass", "hint", "reference"]
    difficulties = set()
    for i, q in enumerate(questions):
        for field in required_fields:
            assert field in q, f"Question {i} missing field: {field}"
            assert isinstance(q[field], str), f"Question {i} field {field} not string"
            assert len(q[field]) > 0, f"Question {i} field {field} is empty"
        difficulties.add(q["difficulty"])
        assert q["difficultyClass"] in ("must", "high", "base"), \
            f"Question {i} invalid difficultyClass: {q['difficultyClass']}"

    # I-17: 难度标签分布
    assert "必问" in difficulties or "must" in [q["difficultyClass"] for q in questions], \
        "Missing 必问 difficulty"

    # I-15: Reference 应包含简历中的技术栈（至少部分问题）
    tech_refs = sum(1 for q in questions if "Spring" in q["reference"] or "Redis" in q["reference"])
    assert tech_refs >= 2, f"Only {tech_refs} references mention resume tech stack"
