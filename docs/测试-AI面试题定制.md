# AI简历优化系统 — AI 面试题个性化生成 测试清单

> **使用说明：** 按编号顺序执行。每完成一项，将 `[ ]` 改为 `[x]`，在"实际结果"栏填写测试结果。中断后可从此文件直接恢复，无需重头开始。
>
> **测试环境：** 后端 `uvicorn main:app --host 0.0.0.0 --port 8000`，前端 `python -m http.server 8080`（在 resume_web 目录下）
>
> **测试时间：** ________ | **测试人：** ________ | **TEST_MODE：** ________

---

## 模块一：环境准备与启动验证

| 编号 | 测试目的 | 前置条件 | 测试步骤 | 测试方法 | 预期结果 | 实际结果 | 状态 |
|------|---------|---------|---------|---------|---------|---------|------|
| I-E01 | 后端服务启动正常 | `.env` 配置完整 | `cd resume-ai/resume_api && uvicorn main:app --host 0.0.0.0 --port 8000` | 终端观察 | 无报错，显示 `Uvicorn running on http://0.0.0.0:8000` | | [ ] |
| I-E02 | 前端服务启动正常 | 无 | `cd resume-ai/resume_web && python -m http.server 8080` | 终端观察 | 无报错，显示 `Serving HTTP on 0.0.0.0 port 8080` | | [ ] |
| I-E03 | 获取有效 token | TEST_MODE=true | POST /auth/wechat-login，body: `{"code":"test_mytestuser"}` | curl: `curl -s -X POST http://127.0.0.1:8000/auth/wechat-login -H "Content-Type: application/json" -d '{"code":"test_mytestuser"}'` | code=200，data 中含 token 字段 | | [ ] |

---

## 模块二：后端 API 测试 — AI 面试题生成 (POST /resume/interview-questions)

| 编号 | 测试目的 | 前置条件 | 测试步骤 | 测试方法 | 预期结果 | 实际结果 | 状态 |
|------|---------|---------|---------|---------|---------|---------|------|
| I-01 | 面试题生成-正常流程 | I-E03 token + resume_text(>100字) + job_description(>20字) | POST /resume/interview-questions，body 含完整简历文本和岗位描述 | curl（SSE流式需 -N）: `curl -s -N -X POST http://127.0.0.1:8000/resume/interview-questions -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" -d '{"resume_text":"张三...Spring Boot...Redis...","job_description":"Java开发工程师..."}'` | SSE流式返回，收到6个 `event: question` 事件 + 1个 `event: complete`；每道题含 q/intent/difficulty/difficultyClass/hint/reference；reference 包含简历中的真实技术栈 | | [ ] |
| I-02 | 面试题生成-resume_text过短 | I-E03 token | POST /resume/interview-questions，resume_text 不足 100 字 | curl: `curl -s -X POST http://127.0.0.1:8000/resume/interview-questions -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" -d '{"resume_text":"太短","job_description":"Java开发工程师岗位，负责后端服务开发与维护"}'` | 返回 422 验证错误，提示 resume_text 最小长度 100 | | [ ] |
| I-03 | 面试题生成-job_description过短 | I-E03 token | POST /resume/interview-questions，job_description 不足 20 字 | curl: `curl -s -X POST http://127.0.0.1:8000/resume/interview-questions -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" -d '{"resume_text":"张三，XX大学计算机专业，熟练掌握Java、Spring Boot、MyBatis、MySQL、Redis。独立完成校园招聘平台项目，负责全栈开发，使用Redis队列优化简历投递接口，响应时间从2秒降到200毫秒，支撑500+用户并发。","job_description":"太短"}'` | 返回 422 验证错误，提示 job_description 最小长度 20 | | [ ] |
| I-04 | 面试题生成-未登录 | 无 | POST /resume/interview-questions，不带 Authorization 头 | curl: `curl -s -X POST http://127.0.0.1:8000/resume/interview-questions -H "Content-Type: application/json" -d '{"resume_text":"张三，XX大学计算机科学与技术专业应届毕业生。熟练掌握Java、Spring Boot、MyBatis、MySQL、Redis等后端技术栈。项目经验：独立完成校园招聘平台，使用Spring Boot + MyBatis构建后端。","job_description":"Java开发工程师岗位，负责后端服务开发与维护。"}'` | 返回 401，未提供认证令牌 | | [ ] |
| I-05 | 面试题生成-无效token | 无 | POST /resume/interview-questions，带伪造 token | curl: `curl -s -X POST http://127.0.0.1:8000/resume/interview-questions -H "Authorization: Bearer fake_token_xyz" -H "Content-Type: application/json" -d '{"resume_text":"张三，XX大学计算机科学与技术专业应届毕业生。熟练掌握Java、Spring Boot、MyBatis、MySQL、Redis等后端技术栈。项目经验：独立完成校园招聘平台。","job_description":"Java开发工程师岗位，负责后端服务开发与维护。"}'` | 返回 401，认证失败 | | [ ] |
| I-06 | 面试题生成-TEST_MODE下可调用 | TEST_MODE=true + I-E03 token | 同 I-01 | curl: 同 I-01 的 SSE 流式 curl 命令 | SSE流式返回，6个question事件正常推送 | | [ ] |

---

## 模块三：前端面试辅导 Hub 页测试

| 编号 | 测试目的 | 前置条件 | 测试步骤 | 测试方法 | 预期结果 | 实际结果 | 状态 |
|------|---------|---------|---------|---------|---------|---------|------|
| I-07 | Demo模式-显示Mock数据 | 无登录 | 访问 `interview-hub.html?mode=demo` | 浏览器访问 `http://127.0.0.1:8080/interview-hub.html?mode=demo` | 显示演示Banner，面试题为张三/Java预设6题，功能正常 | | [ ] |
| I-08 | 未登录-引导登录 | 无登录，无?mode=demo | 直接访问 interview-hub.html | 浏览器访问 `http://127.0.0.1:8080/interview-hub.html` | 显示"请先登录"引导，点击跳转首页 | | [ ] |
| I-09 | 已登录无简历-引导上传 | I-E03 token，sessionStorage 无 resumeText | 登录后访问 interview-hub | 浏览器：登录后将 token 写入 sessionStorage，访问 interview-hub.html | 显示"请先上传简历"，按钮跳转 index.html | | [ ] |
| I-10 | 有简历-首次生成 | I-E03 token + sessionStorage 有 resumeText/jobDescription，无 interviewQuestions | 完成诊断后进入 interview-hub | 浏览器：手动设置 sessionStorage.setItem('resumeText', '...')，sessionStorage.setItem('jobDescription', '...')，访问 interview-hub.html | 加载态 → 6个个性化问题，header动态显示真实简历信息；每个问题可展开模拟作答 | | [ ] |
| I-11 | 有简历-缓存命中 | I-10 已生成过，刷新页面（同标签页） | 刷新 interview-hub.html | 浏览器：F5 刷新页面 | 直接从 sessionStorage 读取，无加载态，立即展示 | | [ ] |
| I-12 | 缓存丢失自动重生成 | I-10 已生成过，手动清除 sessionStorage['interviewQuestions'] | 保留 token/resumeText，清除 interviewQuestions，刷新页面 | 浏览器：DevTools → Application → Session Storage → 删除 interviewQuestions → F5 | 自动重新调 API 生成，不报错 | | [ ] |
| I-13 | API调用失败-显示错误 | 后端未启动或网络断开 | I-10 条件下访问 | 浏览器：停止后端服务，访问 interview-hub.html | 显示错误提示"生成失败"，显示重试按钮 | | [ ] |
| I-14 | 模拟作答功能正常 | questions 已加载 | 展开问题卡片，输入回答，提交 | 浏览器：点击"模拟作答"→ 输入文字 → 点击"提交并对比参考话术" | 对比面板（你的回答 vs 参考话术）正常显示 | | [ ] |

---

## 模块四：AI 输出质量验证

| 编号 | 测试目的 | 前置条件 | 测试步骤 | 测试方法 | 预期结果 | 实际结果 | 状态 |
|------|---------|---------|---------|---------|---------|---------|------|
| I-15 | Reference包含真实简历内容 | I-01 通过 | 检查 I-01 返回的6个reference字段 | 人工检查：读取 API 返回 JSON，检查每个 reference 是否包含简历中的具体技术栈或项目经验 | ≥4个 reference 提到简历中具体技术栈或项目 | | [ ] |
| I-16 | 问题与岗位匹配 | I-01 通过 | 检查6个问题是否围绕目标岗位 | 人工检查：读取 API 返回 JSON，对比每个问题与 JD 中技能要求的关联度 | ≥3个问题直接涉及岗位JD中的技能要求 | | [ ] |
| I-17 | 难度标签分布合理 | I-01 通过 | 检查 difficulty 字段 | 人工检查：统计 difficulty 字段值 | 至少含1个"必问"+1个"高频"+1个"基础" | | [ ] |

---

## 自动化测试

```bash
cd resume-ai/resume_api
pytest tests/test_interview.py -v
```

预期：5 条测试全部 PASSED（TEST_MODE=true）

---

## 测试结果汇总

| 模块 | 通过/总数 | 备注 |
|------|----------|------|
| 模块一：环境准备 | /3 | |
| 模块二：后端 API | /6 | |
| 模块三：前端 Hub 页 | /8 | |
| 模块四：AI 输出质量 | /3 | |
| 自动化测试 | /5 | |
| **合计** | **/25** | |
