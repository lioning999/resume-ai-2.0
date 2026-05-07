# 需求-面试辅导Hub改版

> **文档定位**：本文档合并自 `改版-首页引流与体验闭环.md` 和 `改版-AI面试题个性化生成.md`，定义面试辅导 Hub 页的首页引流方案、AI 个性化面试题生成的完整需求，以及需求变更记录（SSE 流式）。
>
> **最后更新**：2026-05-06 | **分支**：refactor/flatten-architecture

---

## 目录

1. [改动概述](#1-改动概述)
2. [首页引流与体验闭环](#2-首页引流与体验闭环)
3. [AI 面试题个性化生成](#3-ai-面试题个性化生成)
4. [需求变更记录](#4-需求变更记录)
5. [页面桥接](#5-页面桥接)
6. [测试与验证](#6-测试与验证)
7. [文件清单](#7-文件清单)

---

## 1. 改动概述

### 1.1 问题诊断

| 问题 | 说明 |
|------|------|
| 价值主张太窄 | 首页只展示了"简历优化"，但核心竞争力是"从简历到 Offer 的完整方案" |
| 面试辅导藏太深 | 用户要经历 登录→上传→诊断→优化 4 步才能看到 |
| 没有预览 | 用户在付出（登录、上传）之前，完全不知道最终会得到什么 |
| 面试题用 Mock 数据 | interview-hub 原先使用硬编码"张三/Java开发"数据，与真实用户无关 |
| 非流式生成延迟高 | 原设计为同步 JSON 返回，AI 生成平均 76 秒用户无法感知进度 |

### 1.2 改版目标

| 维度 | 目标 |
|------|------|
| 首页引流 | 用户 3 秒感知"这不是又一个简历工具"，30 秒内免费体验核心功能 |
| AI 个性化 | 面试题基于真实简历+岗位生成，非通用模板 |
| 流式体验 | SSE 逐题推送，首题约 8 秒到达，进度条+计时器消除等待焦虑 |
| 零架构影响 | 复用现有 AI 链路（QwenService → AsyncResumeOptimizer），无数据库变更，无新依赖 |

### 1.3 用户旅程

```
用户打开首页
  ├─ 3 秒 → 看到「AI 求职护航 —— 从简历到 Offer」
  ├─ 10 秒 → 看到价值预览卡片区
  ├─ 15 秒 → 点击「免费体验」→ interview-hub.html?mode=demo
  │          自由探索 4 个模块（Mock 数据）
  │          顶部提示条引导上传自己的简历
  ├─ 登录 + 上传 + 诊断 → 优化
  └─ optimization.html → 「进入面试辅导」
      → interview-hub.html（个性化模式，SSE 流式逐题生成）
```

---

## 2. 首页引流与体验闭环

### 2.1 双模式设计

interview-hub.html 同一页面支持两种模式：

| 属性 | 演示模式（demo） | 个性化模式（personalized） |
|------|---------------|------------------------|
| 入口 | 首页"免费体验"按钮 | optimization.html "面试辅导"按钮 |
| URL | `interview-hub.html?mode=demo` | `interview-hub.html`（需带 JWT） |
| 顶部提示条 | 显示「演示模式」+ 引导上传 CTA | 不显示 |
| 数据来源 | 前端 Mock 数据（张三 Java 简历） | 后端 SSE 流式生成 |
| 模拟作答 | 可用 | 可用 |

### 2.2 首页改造（index.html）

**Header 价值主张重构**：
```
改前：「简历智能诊断与优化」→ feature-tag: 快速诊断 / 隐私保护 / 智能优化 / 学生专属
改后：「AI 求职护航 —— 从简历到 Offer」→ feature-tag: AI简历诊断 / 智能优化 / 面试辅导 / 试用期指南
```

**新增价值预览区**（未登录状态下显示）：
- 4 张预览卡片：读懂面试官 / 针对性策略 / AI参考话术 / 试用期指南
- "免费体验"按钮跳转 `interview-hub.html?mode=demo`
- 已登录/已上传用户不显示此区域

### 2.3 Demo 模式提示条

仅 `?mode=demo` + 无 token 时显示：

> 💡 演示模式：以下内容基于示例简历（张三 · Java开发工程师）
> 上传你的简历，AI 为你生成真正属于你的个性化面试策略 →

- 琥珀色背景，CTA 文字用珊瑚红
- 点击 CTA 跳转首页
- 个性化模式下不渲染

---

## 3. AI 面试题个性化生成

### 3.1 架构影响

| 维度 | 判断 | 理由 |
|------|------|------|
| 数据库 | 无变更 | 面试题仅存 sessionStorage，不落库 |
| 计费模型 | 无变更 | 不扣减次数，仅需 JWT 鉴权 |
| AI 链路 | 复用 | QwenService → AsyncResumeOptimizer，新增流式模式（stream=True, enable_thinking=False） |
| 前端路由 | 不变 | interview-hub 仍为独立页面 |

### 3.2 API 接口 — POST /resume/interview-questions

**鉴权**：JWT Bearer Token

**请求**：
```json
{
  "resume_text": "简历全文（≥100字）",
  "job_description": "岗位描述（≥20字）"
}
```

**响应**：`Content-Type: text/event-stream`（SSE 流式逐题推送）

| SSE 事件 | 触发时机 | data 格式 |
|---------|---------|----------|
| `question` | 每道题完成 | `{"q":"...","intent":"...","difficulty":"必问","difficultyClass":"must","hint":"...","reference":"..."}` |
| `heartbeat` | 每 30 秒 | `{}`（空对象，防止代理超时） |
| `complete` | 全部完成 | `{"total":6}` |

**前端消费**（api.js — fetchInterviewQuestionsStream）：
```javascript
// fetch + ReadableStream 模式（非 EventSource，POST 不受限）
const response = await fetch('/resume/interview-questions', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${token}`
  },
  body: JSON.stringify({ resume_text, job_description })
});
// reader.read() 循环解析 SSE 行协议
// question 事件 → 逐题渲染 + 更新进度条
// complete 事件 → 写入 sessionStorage + 清理加载态
```

### 3.3 前端三态逻辑（interview-hub.js）

```
页面加载 → loadQuestions()
  ├─ ?mode=demo + 无 token → Demo 模式（Mock 数据）
  ├─ 有 token + 无 resumeText → 引导"请先上传简历"
  └─ 有 token + 有 resumeText
       ├─ sessionStorage 有 interviewQuestions → 直接渲染 + 自动展开问题面板（缓存命中）
       └─ 无缓存 → 全页遮罩 + SSE 流式加载
            ├─ 显示全页遮罩（页面完整保留在遮罩后，hubGrid 不被破坏）+ 计时器
            ├─ question 事件 → 逐题渲染到 detailPanel（遮罩后不可见）+ 更新进度条
            ├─ complete 事件 → 遮罩 0.5s 淡出 → 存 sessionStorage → 自动展开问题面板
            └─ error 事件 → 遮罩移除 → 错误提示 + 重试按钮（不破坏 hubGrid）
```

### 3.4 SSE 流式渲染 UX

| 阶段 | 展示内容 |
|------|---------|
| 等待连接 | 全页遮罩覆盖，显示"AI 正在分析你的简历，为你生成个性化面试策略，预计需要 15-30 秒" + 进度条 5% + 秒级计时器。HubGrid 完整保留在遮罩后。 |
| 收到首题 | 进度条跳到 17%，遮罩继续覆盖，首题渲染到 detailPanel（遮罩后不可见） |
| 逐题推送 | 进度条递增（17%→33%→50%→67%→83%→100%），遮罩持续覆盖，避免半页渲染的破碎感 |
| 全部完成 | 遮罩 0.5s CSS opacity 淡出 → 自动调用 openDetail() 展开问题详情 → 用户看到完整 6 题 |

### 3.5 后端实现

**QwenService.generate_interview_questions**（services/resume.py）：
- 加载 `prompts/interview.txt` 模板，替换 `{{resume_text}}` `{{job_description}}`
- 调用 `AsyncResumeOptimizer.optimize(stream=True, enable_thinking=False)`
- 关思考模式以大幅降低延迟（约 76s → ~30s）

**ResumeService._create_interview_stream_generator**：
- 从 AI 流式 chunk 中增量提取完整 JSON 对象（`_extract_questions_from_buffer`）
- 每提取到完整 question 对象 → 立即 yield SSE `event: question`
- 30 秒心跳保持连接
- 流结束后最终解析残留 buffer

**ResumeService._extract_questions_from_buffer**：
- 在部分 JSON 流中查找 `{"q":` 模式
- 使用花括号深度计数找到完整 JSON 对象边界
- 解析成功 → 返回；不完整 → 等待更多数据

---

## 4. 需求变更记录

### 4.1 AI 面试题生成：JSON 同步 → SSE 流式

| 项目 | 原设计 | 实际实现 | 原因 |
|------|--------|---------|------|
| 响应格式 | `{code:200, data:{questions:[...]}}` | `text/event-stream` SSE | 降低体感延迟，首题约 8s 到达 |
| AI 调用 | stream=False, enable_thinking=True | stream=True, enable_thinking=False | 关思考模式大幅降延迟 |
| 等待时长 | 平均 76s 无反馈 | 首题 ~8s，全量 ~30s | 用户体验不可接受 |
| 前端 API | `fetchInterviewQuestions()` | `fetchInterviewQuestionsStream(onQuestion, onComplete, onError)` | 支持逐题渲染回调 |
| 加载态 | "预计需要 10-30 秒" 静态提示 | 进度条 + 秒级计时器 + 逐题计数 | 消除"卡住了"的焦虑 |
| 接口路径 | 原设计 `/api/interview/questions` | 实际 `/resume/interview-questions` | 遵循项目 `/resume/` 前缀规范 |
| 响应字段 | `question`, `reference_answer` | `q`, `reference` | 精简字段名 |

### 4.2 提示词演进（prompts/interview.txt）

| 版本 | 特点 |
|------|------|
| v1（初始） | 无防幻觉规则，题型不均衡（全技术），重点在参考话术 |
| v2（重写） | 5 部分结构：锚定原则（防编造）+ 题型分布（自我介绍1+技术深挖2+基础1+行为面试1+职业规划1）+ 质量要求 + 输出格式 + JSON-only |

### 4.3 首页价值主张

| 项目 | 原设计 | 改版 |
|------|--------|------|
| Header 标题 | "简历智能诊断与优化" | "AI 求职护航 —— 从简历到 Offer" |
| 用户感知 | 工具型（又一个简历工具） | 方案型（完整拿到 Offer 的方案） |
| 面试辅导入口 | 藏太深（4 步后可见） | 首页即可免费体验 demo |

### 4.4 SSE 加载态：半页进度条 → 全页遮罩

| 项目 | 原设计 | 实际实现 | 原因 |
|------|--------|---------|------|
| 加载态位置 | hubGrid 区域（替换 innerHTML） | 全页 fixed 遮罩（position:fixed, z-index:1000, 背景 `var(--bg)`） | 半页加载+静态区完整渲染造成"页面坏了"的破碎感 |
| hubGrid 卡片 | 被 innerHTML 摧毁 | 完整保留在遮罩后 | 加载完成前不破坏页面结构 |
| 进度来源 | SSE question 事件计数（与现在相同） | 不变 | 进度条不撒谎——真实反映 AI 已输出题数 |
| 完成后 | 用户需手动点击卡片查看问题 | 自动调用 openDetail() 展开问题面板 | 用户从 optimization 点"进入面试辅导"的意图就是直接看题 |
| 遮罩消失 | 无过渡动画 | 0.5s CSS opacity 淡出 | 平滑过渡，强化"AI 为你准备好了"的感知 |
| 缓存命中 | 仅渲染问题 | 渲染问题 + 自动展开 openDetail() | 同样跳过手动点击卡片步骤 |
| 错误展示 | 替换 hubGrid innerHTML | insertAdjacentHTML 在 hubGrid 上方插入 error banner | 不破坏页面结构，"重新生成"按钮清除 banner 后重新加载 |

---

## 5. 页面桥接

### 5.1 optimization.html — 面试辅导入口

在优化结果下方新增引导卡：

> 🎉 简历优化完成！下一步：准备面试
> 基于你的优化简历，AI 已为你生成了 6 个高频问题、回答策略和参考话术
> [进入面试辅导 →]

### 5.2 diagnose.html — CTA 强化

- 诊断结果上方显示优先级引导（"你的简历在项目经验深度和关键词匹配两个维度最需要改善"）
- 底部 CTA 改为引导卡形式（"诊断完成 —— 下一步：AI 深度优化"）

---

## 6. 测试与验证

### 6.1 自动化测试

```bash
cd resume-ai/resume_api
TEST_MODE=true pytest tests/test_interview.py -v
```

5 条测试覆盖：I-04 未登录拦截 / I-05 假 token 拦截 / I-02 resume_text 过短 / I-03 job_description 过短 / I-01+06 正常流程（Mock AI SSE 流式解析 + 结构校验）

### 6.2 手工测试清单

| 编号 | 测试目的 | 方法 | 预期 |
|------|---------|------|------|
| I-07 | Demo 模式 Mock 数据 | 访问 `interview-hub.html?mode=demo` | 演示 Banner + 张三预设 6 题 |
| I-08 | 未登录引导 | 直接访问 interview-hub | "请先登录" + 跳转按钮 |
| I-09 | 已登录无简历 | token + 无 resumeText | "请先上传简历" + 跳转按钮 |
| I-10 | 首次生成 | token + resumeText | 进度条 → 6 题逐题渲染 → 缓存 |
| I-11 | 缓存命中 | 刷新页面 | 直接渲染，无加载态 |
| I-12 | 缓存丢失重生成 | 清除 interviewQuestions 后刷新 | 自动重新 SSE 生成 |
| I-13 | API 失败 | 后端停止时访问 | 错误提示 + 重试按钮 |
| I-14 | 模拟作答 | 展开 → 输入 → 提交 | 对比面板正常显示 |

### 6.3 首页验收

- [ ] Header 标题变为"AI 求职护航 —— 从简历到 Offer"
- [ ] 未登录状态下预览卡片区正常显示
- [ ] "免费体验"按钮跳转 `interview-hub.html?mode=demo`
- [ ] Demo 提示条 CTA 跳转首页
- [ ] 已登录用户进入个性化模式

---

## 7. 文件清单

| 文件 | 操作 | 说明 |
|------|------|------|
| `resume_api/prompts/interview.txt` | **新建** | 面试题生成提示词（v2 防幻觉+题型分布） |
| `resume_api/models.py` | 修改 | 新增 InterviewRequest（resume_text≥100字, job_description≥20字） |
| `resume_api/services/resume.py` | 修改 | QwenService + ResumeService SSE 流式生成 + 增量解析 |
| `resume_api/routes/resume.py` | 修改 | POST /resume/interview-questions → StreamingResponse |
| `resume_api/tests/test_interview.py` | **新建** | 5 条自动化测试（Mock AI） |
| `resume_web/index.html` | 修改 | Header 重构 + 价值预览卡片区 |
| `resume_web/interview-hub.html` | 修改 | Demo 提示条 + resume-context 动态化 |
| `resume_web/optimization.html` | 修改 | 面试辅导引导卡 |
| `resume_web/diagnose.html` | 修改 | 优先级引导 + CTA 强化 |
| `resume_web/static/js/api.js` | 修改 | fetchInterviewQuestionsStream（fetch+ReadableStream SSE） |
| `resume_web/static/js/interview-hub.js` | 重写 | 三态分发 + SSE 流式逐题渲染 + 进度条 + 计时器 |
| `resume_web/static/js/pages/ (split into index/diagnose/optimization/payment + shared.js)` | 修改 | 精简冗余 |

**总改动量**：4 后端文件 + 8 前端文件，零新依赖，零数据库变更。

---

> **关联文档**：[需求-面试辅导与求职护航.md](需求-面试辅导与求职护航.md) — 产品定位、模块设计、交互规范 |
> [开发-API接口规范.md](开发-API接口规范.md) — SSE 接口详情 |
> [开发-前端页面流程与状态管理文档.md](开发-前端页面流程与状态管理文档.md) — sessionStorage 状态管理
