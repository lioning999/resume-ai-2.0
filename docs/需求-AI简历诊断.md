# 需求-AI简历诊断与优化 v3.0

> **文档定位**：定义 AI 简历诊断与优化的完整需求。第一部分覆盖诊断流程（非流式、ATS模拟器视角、5维度+优先级+关键词匹配、JSON输出）；第二部分覆盖优化流程（流式SSE、3场景A/B/C、诊断驱动修复、文本输出）。作为后端开发和前端交互的唯一需求基准。
>
> **最后更新**：2026-05-03

---

## 目录

### 第一部分：AI 简历诊断

1. [功能概述](#1-功能概述)
2. [诊断流程](#2-诊断流程)
3. [AI Prompt 规范](#3-ai-prompt-规范)
4. [AI 调用规范](#4-ai-调用规范)
5. [次数扣减规范（诊断）](#5-次数扣减规范)
6. [API 接口规范（诊断）](#6-api-接口规范)
7. [前端交互规范（诊断）](#7-前端交互规范)
8. [响应数据格式（诊断）](#8-响应数据格式)
9. [异常处理规范（诊断）](#9-异常处理规范)
10. [验证清单（诊断）](#10-验证清单)

### 第二部分：AI 简历优化

11. [优化功能概述](#11-优化功能概述)
12. [优化流程](#12-优化流程)
13. [AI 优化 Prompt 规范](#13-ai-优化-prompt-规范)
14. [流式输出规范（SSE）](#14-流式输出规范sse)
15. [次数扣减规范（优化）](#15-次数扣减规范)
16. [API 接口规范（优化）](#16-api-接口规范)
17. [前端交互规范（优化）](#17-前端交互规范)
18. [响应数据格式（优化）](#18-响应数据格式)
19. [异常处理规范（优化）](#19-异常处理规范)
20. [验证清单（优化）](#20-验证清单)

---

## 1. 功能概述

### 1.1 一句话定位

用户上传简历并填写岗位描述后，AI 从 5 个维度对简历进行诊断分析，返回评级、建议和总结，并扣减 1 次诊断次数。

### 1.2 核心流程

```
前端提交(job_description + cleaned_text, JWT)
  → 后端预检查(次数>0)
  → 释放数据库连接
  → 调用通义千问 AI (非流式，stream=False)
  → 解析 AI 返回的 JSON
  → 重新获取数据库连接
  → 事务内扣减 diagnose_remain - 1 (version乐观锁)
  → 返回诊断结果 + 剩余次数
```

### 1.3 涉及文件

| 层级 | 文件 | 职责 |
|------|------|------|
| 路由层 | [routes/resume.py](../resume-ai/resume_api/routes/resume.py) | Pydantic校验(DiagnoseRequest)、JWT注入、返回{code,data,message} |
| 服务层 | [services/resume.py](../resume-ai/resume_api/services/resume.py) | 预检查、编排AI调用、次数扣减、事务管理 |
| AI 调用 | [services/resume.py:QwenService](../resume-ai/resume_api/services/resume.py#L196-L277) | 通义千问 API 调用、token 截断、JSON解析 |
| Prompt | [prompts/diagnose.txt](../resume-ai/resume_api/prompts/diagnose.txt) | AI 诊断提示词模板（纯文本，非技术人员可编辑） |
| JSON 解析 | [utils/json_parser.py](../resume-ai/resume_api/utils/json_parser.py) | safe_parse_json 安全解析 |
| 模型层 | [models.py](../resume-ai/resume_api/models.py) | DiagnoseRequest/DiagnoseResponse Pydantic模型 |
| 前端 | [resume_web/static/js/api.js](../resume-ai/resume_web/static/js/api.js) | diagnoseResume() |
| 前端 | [resume_web/static/js/main.js](../resume-ai/resume_web/static/js/main.js) | startDiagnosisProcess() 诊断流程+进度UI |
| 前端 | [resume_web/diagnose.html](../resume-ai/resume_web/diagnose.html) | 诊断报告展示页面 |

---

## 2. 诊断流程

### 2.1 完整时序（[services/resume.py:313-388](../resume-ai/resume_api/services/resume.py#L313-L388)）

```
diagnose_resume(job_description, resume_text, openid)
│
├─ 1. 输入验证
│   ├─ _validate_resume_text(): 非空、≤10000字符、无XSS
│   ├─ _validate_job_description(): 非空、≤1000字符
│   └─ _validate_openid(): 非空、10~50字符
│
├─ 2. 预检查事务
│   ├─ 获取数据库连接
│   ├─ START TRANSACTION
│   ├─ SELECT diagnose_remain, version FROM members WHERE openid=?
│   ├─ 不存在 → HTTP 404 "会员不存在"
│   ├─ diagnose_remain ≤ 0 → HTTP 400 "诊断次数不足"
│   ├─ COMMIT（释放连接）
│   └─ 关闭连接 ← ★ 关键：AI调用前必须释放连接
│
├─ 3. AI 调用（无数据库连接持有）
│   ├─ async with QwenService(Config) as qwen_service
│   ├─ qwen_service.diagnose_resume(job_description, resume_text)
│   │   ├─ 截断超长文本
│   │   ├─ 替换 Prompt 模板变量
│   │   ├─ 调用 AI API (stream=False, enable_thinking=True, timeout=120s)
│   │   ├─ safe_parse_json(raw_result)
│   │   └─ 校验必填字段(dimensions, overall, summary)
│   └─ 返回 dict
│
├─ 4. 扣减事务
│   ├─ 重新获取数据库连接
│   ├─ START TRANSACTION
│   ├─ _deduct_quota('diagnose_remain', version乐观锁)
│   │   ├─ UPDATE members SET diagnose_remain=diagnose_remain-1, version=version+1
│   │   │   WHERE openid=? AND diagnose_remain>0 AND version=?
│   │   ├─ affected_rows=0 → 查当前值判断原因（次数不足/版本冲突/其他）
│   │   └─ 验证扣减后值 = 预期值
│   ├─ COMMIT
│   └─ 返回 (diagnose_result, new_remain)
│
└─ 5. 路由层包装
    └─ 返回 {code:200, message:"诊断成功", data:{diagnose_result, diagnose_remain}}
```

### 2.2 关键设计决策

| 决策 | 原因 |
|------|------|
| AI 调用前释放数据库连接 | 防止 AI 调用期间（最长120s，thinking模式）占用连接，导致连接池耗尽 |
| 非流式调用（stream=False） | 诊断需要完整 JSON 结果，不适合流式输出 |
| 乐观锁扣减（version 字段） | 防止并发重复扣减，MVP 轻量级方案 |
| AI 失败不回滚次数 | AI 异常时事务回滚，次数不扣减 |

---

## 3. AI Prompt 规范

### 3.1 Prompt 模板

文件：[prompts/diagnose.txt](../resume-ai/resume_api/prompts/diagnose.txt)

模板变量（服务层动态替换）：
- `{{job_description}}` → 用户输入的岗位描述
- `{{resume_text}}` → 清洗后的简历文本

### 3.2 5 个诊断维度

| # | 维度 | 优先级 | 说明 | 评级 |
|---|------|--------|------|------|
| 1 | 技能匹配度 | P0 | JD 核心技能在简历中的出现情况和深度，区分"提到"vs"深度掌握"，找出缺失硬性技能 | 优秀 / 合格 / 待提升 |
| 2 | 经验说服力 | P0 | 经历描述是否有量化数据支撑？是否体现个人贡献？是否展示技术深度？ | 优秀 / 合格 / 待提升 |
| 3 | 业务契合度 | P0 | 求职方向是否与 JD 一致？业务/行业背景是否相关？技术栈是否匹配岗位级别？ | 优秀 / 合格 / 待提升 |
| 4 | 内容完整性 | P1 | JD 要求的必要模块是否齐全？是否缺少加分项？注意：不检查姓名/电话/邮箱 | 优秀 / 合格 / 待提升 |
| 5 | 竞争力差异化 | P1 | 是否有独特亮点（奖项、证书、高影响力项目）？有无脱颖而出的要素？ | 优秀 / 合格 / 待提升 |

### 3.3 Prompt 要求

- AI 角色定位：**ATS 简历筛选系统模拟器 + 资深 HR 专业判断视角**，模拟简历投递后的真实筛选过程
- 每个维度输出 `priority`（P0硬伤/P1弱项/P2优化项）和 `issue_quote`（简历原文10-40字摘录）
- 同时提取关键词匹配：`matching_keywords`（JD 要求且在简历中出现）和 `missing_keywords`（JD 要求但缺失）
- 输出必须是纯 JSON，不包含任何额外说明文字
- 目的：便于后端 `json.loads()` 精确解析

---

## 4. AI 调用规范

### 4.1 配置项

| 配置项 | 环境变量 | 典型值 |
|--------|----------|--------|
| API Key | `DASHSCOPE_API_KEY` | 从阿里云百炼获取 |
| Base URL | `DASHSCOPE_BASE_URL` | `https://dashscope.aliyuncs.com/compatible-mode/v1` |
| 模型 | `QWEN_MODEL_NAME` | `qwen-plus` |
| 温度 | `QWEN_TEMPERATURE` | `0.7`（默认值，thinking模式不使用此参数） |
| 最大 Token | `QWEN_MAX_TOKENS` | `2048`（思考模式使用 `QWEN_REQUEST_TK_MAX_TOKENS=4096`） |
| 超时 | `QWEN_REQUEST_TIMEOUT` / `QWEN_REQUEST_TK_TIMEOUT` | `60s`（普通）/ `120s`（thinking模式） |

### 4.2 调用方式

```python
# [services/resume.py:238-267] QwenService.diagnose_resume()
async with QwenService(Config) as qwen_service:
    diagnose_result = await qwen_service.diagnose_resume(job_description, resume_text)
```

- **模式**：`stream=False`, `enable_thinking=True`（非流式+思考模式，等待完整响应）
- **超时**：120 秒（`QWEN_REQUEST_TK_TIMEOUT`），思考模式下 AI 需要更长时间推理
- **重试**：无自动重试（MVP 阶段）
- **客户端**：OpenAI 兼容 SDK (`AsyncOpenAI`)

### 4.3 JSON 解析策略

[utils/json_parser.py](../resume-ai/resume_api/utils/json_parser.py) `safe_parse_json()`：

```
1. data is None → 返回 fallback
2. data 已是 dict/list → 直接返回
3. data 不是字符串 → 返回 fallback
4. json.loads(data) → 成功返回 dict
5. JSONDecodeError → 返回 fallback
```

### 4.4 必填字段校验

AI 返回的 JSON 必须包含三个字段，缺失时填充默认值：

```python
required = ["dimensions", "overall", "summary"]
# dimensions 缺失 → []（空数组）
# overall 缺失 → ""
# summary 缺失 → ""
```

`overall` 字段为字符串类型（如 `"待优化简历"` / `"合格简历"` / `"优秀简历"`），这是正确设计——总体评级用字符串简洁明了，具体分析在 dimensions 中展开。

---

## 5. 次数扣减规范

### 5.1 扣减 SQL

```sql
-- [services/resume.py:398-402] _deduct_quota()
UPDATE members
SET diagnose_remain = diagnose_remain - 1,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE openid = ? AND diagnose_remain > 0 AND version = ?
```

### 5.2 乐观锁机制

- **条件**：`version = ?`（预检查时读取的版本号）
- **冲突**：`affected_rows = 0` → 重新查询判断原因：
  - 次数 ≤ 0 → HTTP 400
  - 版本变化 → HTTP 409 "数据已被修改，请重试"
  - 其他 → HTTP 500

### 5.3 扣减后验证

扣减后重新查询 `diagnose_remain`，校验实际值是否等于 `current_remain - 1`，不一致时记录 ERROR 日志（不中断流程）。

### 5.4 新用户赠送

- 新用户首次微信登录 → `INSERT ... ON DUPLICATE KEY UPDATE`（不更新次数字段）
- 初始 `diagnose_remain = 5`

---

## 6. API 接口规范

### 6.1 POST /resume/diagnose

**认证**：需要 JWT（`Authorization: Bearer {token}`）

**请求体**：
```json
{
  "job_description": "Java开发工程师，3年经验...",
  "resume_text": "张三 | 手机: 138xxxx8888..."
}
```

**Pydantic 模型**（[models.py:23-25](../resume-ai/resume_api/models.py#L23-L25)）：

```python
class DiagnoseRequest(BaseModel):
    resume_text: str = Field(..., description="简历文本")
    job_description: str = Field(..., description="职位描述")
```

**字段约束**：
| 字段 | 最大长度 | 必填 |
|------|----------|------|
| `resume_text` | 10000 | ✅ |
| `job_description` | 1000 | ✅ |

### 6.2 成功响应（HTTP 200）

```json
{
  "code": 200,
  "message": "诊断成功",
  "data": {
    "diagnose_result": {
      "matching_keywords": ["Python", "MySQL", "Flask"],
      "missing_keywords": ["Docker", "FastAPI", "Redis"],
      "dimensions": [
        {
          "name": "技能匹配度",
          "level": "待提升",
          "priority": "P0",
          "issue_quote": "简历中未找到Docker相关经验",
          "suggestion": "JD明确要求Docker，这是硬性条件。有相关经验请务必补充；没有的话建议快速上手并添加一个Docker项目。"
        },
        {"name": "经验说服力", "level": "合格", "priority": "P1", "issue_quote": "...", "suggestion": "..."},
        {"name": "业务契合度", "level": "待提升", "priority": "P0", "issue_quote": "...", "suggestion": "..."},
        {"name": "内容完整性", "level": "优秀", "priority": "P1", "issue_quote": "...", "suggestion": "..."},
        {"name": "竞争力差异化", "level": "合格", "priority": "P1", "issue_quote": "...", "suggestion": "..."}
      ],
      "overall": "待优化简历",
      "summary": "核心问题是缺少JD要求的Docker和K8s关键词，这会导致ATS初筛不通过。优先补充这两项后再投递。"
    },
    "diagnose_remain": 4
  }
}
```

**响应头**：
```
Cache-Control: no-cache, no-store, must-revalidate
Pragma: no-cache
Expires: 0
```

### 6.3 错误响应

| 场景 | HTTP | message |
|------|------|---------|
| 参数缺失/格式错误 | 400 | Pydantic 校验信息 |
| 简历文本为空 | 400 | "简历文本不能为空" |
| 简历文本 > 10000 字符 | 400 | "简历文本过长，最大10000字符" |
| 职位描述为空 | 400 | "职位描述不能为空" |
| 职位描述 > 1000 字符 | 400 | "职位描述过长，最大1000字符" |
| 简历包含 XSS（script/onload/onerror） | 400 | "简历文本包含不安全内容" |
| 诊断次数不足 | 400 | "诊断次数不足" |
| 未提供 token | 401 | "未提供认证令牌" |
| token 无效 | 401 | "认证失败：JWTError" |
| 会员不存在 | 404 | "会员不存在" |
| AI 服务调用失败 | 502 | "AI服务暂时不可用" |

---

## 7. 前端交互规范

### 7.1 诊断发起

[main.js:637-726](../resume-ai/resume_web/static/js/main.js#L637-L726) `startDiagnosisProcess()`：

```
1. 创建诊断模态框（全屏遮罩 + 进度条 + 6步进度指示器）
2. 启动 60 秒倒计时
3. 调用 uploadResume(file) → 获取 cleaned_text
4. 并行执行：
   ├─ 进度动画更新 (6步模拟: 解析→分析→评估→审核→分析→生成)
   └─ diagnoseResume(job, resumeText)
5. 诊断完成 → 进度跳至 100%
6. 结果存入 sessionStorage (diagnoseResult, diagnoseRemain, resumeText, jobDescription)
7. 跳转到 diagnose.html
```

### 7.2 进度模拟

- 6 个步骤，每步约 3 秒（总计约 18 秒）
- 诊断实际耗时通常 10-30 秒
- 若诊断早于进度完成 → 标记完成，阻止进度回退
- 进度仅用于 UI 体验，不反映真实 AI 状态

### 7.3 诊断结果渲染

[main.js:892-994](../resume-ai/resume_web/static/js/main.js#L892-L994) `renderDiagnoseResult()`：

- **关键词匹配卡片**：`matching_keywords`（绿色标签）+ `missing_keywords`（红色标签）
- **优先级徽章**：P0 红色 / P1 黄色 / P2 灰色，维度按 P0→P1→P2 排序
- **issue_quote 引用框**：灰色背景引用块展示简历原文问题位置
- **通过项**（优秀/良好）→ 绿色列表，带 ✓ 图标
- **待提升项**→ 红色列表，带 ✗ 图标和具体建议
- **总结** → 顶部评级卡片，根据 `overall` 动态显示颜色
- 若 `dimensions` 为空 → 不渲染（列表保持空状态）

### 7.4 诊断页面 JWT 验证

[main.js:997-1020](../resume-ai/resume_web/static/js/main.js#L997-L1020)：

```
页面加载时：
  → getMemberInfo() 验证 JWT
  → 成功：更新剩余次数显示
  → 失败(401)：清除 token，2 秒后跳转到 index.html
```

### 7.5 次数不足处理

[main.js:824-838](../resume-ai/resume_web/static/js/main.js#L824-L838)：

```
diagnose_remain ≤ 0 时：
  → 不发起诊断
  → 直接跳转到 payment.html?from=diagnose
```

---

## 8. 响应数据格式

### 8.1 `diagnose_result` 结构

```typescript
interface DiagnoseResult {
  matching_keywords: string[];  // JD要求且在简历中出现的关键词
  missing_keywords: string[];   // JD要求但简历中缺失的关键词
  dimensions: Dimension[];      // 5个维度的诊断结果
  overall: string;              // 总体评价："待优化简历" | "合格简历" | "优秀简历"
  summary: string;              // 总结核心问题和改进方向
}

interface Dimension {
  name: string;                 // 维度名称
  level: "优秀" | "合格" | "待提升";  // 评级
  priority: "P0" | "P1" | "P2";     // P0硬伤/P1弱项/P2优化项
  issue_quote: string;          // 简历原文摘录10-40字，缺失写"简历中未找到[内容]"
  suggestion: string;           // 学姐/学长口吻，具体可操作建议
}
```

### 8.2 数据约束

| 字段 | 类型 | 说明 |
|------|------|------|
| `matching_keywords` | string[] | JD要求且在简历中出现的技能/经验关键词 |
| `missing_keywords` | string[] | JD要求但简历中未出现的关键词 |
| `dimensions` | Array | 必须包含 5 个维度，每个含 name/level/priority/issue_quote/suggestion |
| `overall` | String | 总体评级字符串（待优化简历/合格简历/优秀简历） |
| `summary` | String | 1-2句话总结核心问题和改进方向 |

### 8.3 优先级定义

| 级别 | 含义 | 判断标准 |
|------|------|---------|
| **P0** | 硬伤，会导致直接淘汰 | 核心技能缺失、求职方向错误、JD关键要求不满足 |
| **P1** | 弱项，显著降低竞争力 | 经历描述缺乏说服力、缺少加分模块、无差异化亮点 |
| **P2** | 优化项，锦上添花 | 措辞可以更精准、某些描述可以更量化 |

---

## 9. 异常处理规范

### 9.1 AI 调用失败

```python
# [services/resume.py:253-259]
except Exception as e:
    return {
        "dimensions": [],
        "overall": {"score": 0, "suggestions": ["AI服务暂时不可用，请稍后重试"]},
        "summary": "AI服务暂时不可用，请稍后重试"
    }
```

- AI 异常时返回降级结果（而非抛异常）
- 次数不扣减（事务已提交，但扣减发生在 AI 成功之后）
- 前端仍可渲染诊断页面（显示降级提示）

### 9.2 JSON 解析失败

- `safe_parse_json()` 返回 fallback（带 error 标记的 dict）
- 必填字段缺失检查会填充默认值
- 确保前端始终拿到合法 JSON

### 9.3 事务回滚

```
AI 调用前: COMMIT（预检查通过，释放连接）
AI 调用失败: 次数未扣减 ✓
AI 调用成功 → 扣减失败: ROLLBACK，返回错误
AI 调用成功 → 扣减成功: COMMIT
```

---

## 10. 验证清单

### 10.1 正常流程

- [ ] 有诊断次数时 → HTTP 200，返回 5 维度诊断结果
- [ ] `diagnose_remain` 扣减 1 次（5→4→3...）
- [ ] AI 返回完整的 `dimensions`、`overall`、`summary` 字段
- [ ] 诊断页面正确渲染通过项/待提升项
- [ ] 诊断页面正确显示剩余次数
- [ ] 前端进度动画正常运行

### 10.2 异常处理

- [ ] 诊断次数为 0 → HTTP 400 "诊断次数不足"
- [ ] 简历文本为空 → HTTP 400 "简历文本不能为空"
- [ ] 职位描述为空 → HTTP 400 "职位描述不能为空"
- [ ] 无 token → HTTP 401
- [ ] 无效 token → HTTP 401
- [ ] 会员不存在 → HTTP 404
- [ ] AI 返回非 JSON → 降级结果返回
- [ ] AI 超时 → HTTP 502
- [ ] 并发扣减 → version 冲突时 HTTP 409

### 10.3 页面权限

- [ ] 无登录状态访问 diagnose.html → 重定向到 index.html
- [ ] token 过期时访问 diagnose.html → 清除 token → 重定向
- [ ] 直接访问 diagnose.html（无 sessionStorage 数据）→ 提示过期 → 重定向

### 10.4 安全检查

- [ ] XSS 检测（script、onload、onerror）→ HTTP 400
- [ ] openid 由 JWT 提取（非前端传入）
- [ ] 日志中 openid 已脱敏（mask_openid）
- [ ] 日志中简历文本只记录长度

---

# 第二部分：AI 简历优化

---

## 11. 优化功能概述

### 11.1 一句话定位

基于诊断结果和用户选择的优化场景（A/B/C），AI 根据诊断报告中的问题清单（fix_list）和目标岗位（job_description），流式输出针对性修复后的完整简历。优化 ≠ 重写——只修改诊断指出的问题位置，保留用户原有内容。

### 11.2 核心流程

```
前端提交(resume_text + version + job_description + fix_list + stream=true, JWT)
  → 后端预检查(optimize_remain>0)
  → 如果 stream=true → 走流式路径
  │   ├─ 释放数据库连接
  │   ├─ 调用通义千问 AI (stream=True, AsyncOpenAI)
  │   ├─ 收到第一个 AI chunk → 重连数据库 → 扣减次数
  │   ├─ 逐块推送 SSE 事件（chunk → done/error）
  │   └─ 心跳 30s 保持连接
  └─ 如果 stream=false → 走同步路径
      ├─ 释放数据库连接
      ├─ 调用 AI (stream=False)
      ├─ 重连数据库 → 扣减次数
      └─ 返回 {optimized_text, optimize_remain}
```

### 11.3 与诊断模块的关系

| 维度 | 诊断 | 优化 |
|------|------|------|
| AI 调用模式 | 非流式（stream=False） | 流式为主（stream=True），同步备用 |
| 扣减字段 | diagnose_remain | optimize_remain |
| 超时 | 120s（thinking模式） | 180s（流式） |
| Prompt | diagnose.txt | optimize.txt |
| 输入参数 | job_description + resume_text | resume_text + version + job_description + fix_list |
| 输出 | JSON（matching_keywords, missing_keywords, dimensions, overall, summary） | 纯文本（针对性修复后的完整简历） |
| 前端展示 | diagnose.html（结果报告） | optimization.html（流式渲染） |
| 新用户赠送 | 5 次 | 0 次（需购买） |

### 11.4 涉及文件

| 层级 | 文件 | 职责 |
|------|------|------|
| 路由层 | [routes/resume.py](../resume-ai/resume_api/routes/resume.py#L35-L49) | Pydantic校验(OptimizeRequest)、JWT注入、流式/同步分发 |
| 服务层 | [services/resume.py:434-525](../resume-ai/resume_api/services/resume.py#L434-L525) | 预检查、编排AI调用、流式/同步路径 |
| 流式生成器 | [services/resume.py:528-606](../resume-ai/resume_api/services/resume.py#L528-L606) | SSE事件生成、心跳、扣减时机控制 |
| 同步路径 | [services/resume.py:609-651](../resume-ai/resume_api/services/resume.py#L609-L651) | 非流式AI调用、扣减、返回 |
| AI 引擎 | [services/resume.py:135-193](../resume-ai/resume_api/services/resume.py#L135-L193) | AsyncResumeOptimizer（异步 OpenAI 客户端） |
| Prompt | [prompts/optimize.txt](../resume-ai/resume_api/prompts/optimize.txt) | AI 优化提示词模板（纯文本） |
| 模型层 | [models.py:28-31](../resume-ai/resume_api/models.py#L28-L31) | OptimizeRequest、OptimizeResponse |
| 前端优化页 | [resume_web/optimization.html](../resume-ai/resume_web/optimization.html) | 流式输出展示、下载、复制 |
| 前端 API | [resume_web/static/js/api.js:520-671](../resume-ai/resume_web/static/js/api.js#L520-L671) | optimizeResumeStream() SSE 消费 |
| 前端控制 | [resume_web/static/js/main.js:1089-1273](../resume-ai/resume_web/static/js/main.js#L1089-L1273) | 优化流程编排、重试、渲染 |

---

## 12. 优化流程

### 12.1 完整时序 — 流式路径

```
optimize_resume(resume_text, version, openid, stream=True)
│
├─ 1. 输入验证
│   ├─ _validate_resume_text(): 非空、≤10000字符、无XSS
│   ├─ _validate_version(): 只接受 A/B/C（大小写均可）
│   └─ _validate_openid(): 10~50字符
│
├─ 2. 预检查事务
│   ├─ START TRANSACTION
│   ├─ SELECT optimize_remain, updated_at, version FROM members WHERE openid=?
│   ├─ 会员不存在 → HTTP 404
│   ├─ optimize_remain ≤ 0 → 查询是否存在 pending 订单
│   │   ├─ 有 10 分钟内的 pending 订单 → HTTP 400 "支付处理中"
│   │   └─ 无 → HTTP 400 "优化次数不足"
│   ├─ COMMIT + 关闭连接
│   │
├─ 3. 流式路径（stream=True）
│   ├─ 返回 StreamingResponse(media_type="text/event-stream")
│   │   │
│   │   ├─ 创建 AsyncResumeOptimizer
│   │   ├─ 调用 AI (stream=True) → 获取 AsyncGenerator
│   │   │
│   │   ├─ 异步遍历 chunk：
│   │   │   ├─ 心跳：超过 30s 无输出 → yield "event: heartbeat\ndata: {}\\n\\n"
│   │   │   ├─ 第一个 chunk 到达（AI 连接成功）：
│   │   │   │   ├─ ★ 重连数据库 + START TRANSACTION
│   │   │   │   ├─ _deduct_quota('optimize_remain', version乐观锁)
│   │   │   │   ├─ COMMIT
│   │   │   │   └─ 记录 new_optimize_remain
│   │   │   └─ 每个 chunk → yield "data: {event:'chunk', optimized_text:'...'}\\n\\n"
│   │   │
│   │   ├─ 流正常结束：
│   │   │   ├─ 有输出 → yield "data: {event:'done', optimize_remain:N}\\n\\n"
│   │   │   └─ 无输出 → yield "data: {event:'error', message:'AI返回空内容'}\\n\\n"
│   │   │
│   │   └─ 异常：
│   │       └─ yield "data: {event:'error', message:'...', code:...}\\n\\n"
│   │
│   └─ 响应头：Cache-Control: no-cache, Connection: keep-alive
```

### 12.2 完整时序 — 同步路径（stream=False）

```
optimize_resume(resume_text, version, openid, stream=False)
│
├─ 1. 输入验证（同流式）
├─ 2. 预检查事务（同流式）
│
├─ 3. 同步路径（stream=False）
│   ├─ AsyncResumeOptimizer.optimize(stream=False) → str
│   ├─ 解析结果：尝试提取 optimized_text / content 字段
│   │   ├─ 如果是 dict → 提取 "optimized_text" 或 "content" 字段
│   │   └─ 如果是 str → 直接作为优化文本
│   ├─ 重连数据库 + START TRANSACTION
│   ├─ _deduct_quota('optimize_remain', version乐观锁)
│   ├─ COMMIT
│   └─ 返回 {"optimized_text": "...", "optimize_remain": N}
│
└─ 4. 路由层包装
    └─ 返回 {code:200, message:"优化成功", data:{optimized_text, optimize_remain}}
```

### 12.3 关键设计决策

| 决策 | 原因 |
|------|------|
| 流式扣减在第一个 chunk 到达后 | AI 调用成功后才扣减，避免 AI 失败时误扣 |
| 流式先返回 StreamingResponse 再处理 | 前端立即收到响应头，减少等待焦虑 |
| 心跳 30s | AI 生成较慢时保持连接不被中间代理关闭 |
| version 参数大小写不敏感 | 用户便利性，A/a 等效 |
| 同步路径保留 | 兼容不支持 SSE 的客户端或调试场景 |

---

## 13. AI 优化 Prompt 规范

### 13.1 Prompt 模板

文件：[prompts/optimize.txt](../resume-ai/resume_api/prompts/optimize.txt)

模板变量（服务层动态替换）：
- `{{resume_text}}` → 原始简历文本
- `{{version}}` → 优化场景（A/B/C）
- `{{job_description}}` → 目标岗位描述
- `{{fix_list}}` → 诊断提取的修复清单（P0+P1 项）

### 13.2 三个优化场景

| 场景 | 侧重方向 | 适用岗位 |
|------|----------|---------|
| **A** | 技术深度 | 技术研发岗，突出技术栈深度、项目难点、解决方案、性能指标 |
| **B** | 业务影响力 | 产品/运营/管理岗，突出业务影响、团队协作、项目规模、增长数据 |
| **C** | 通用型 | 混合岗/不确定方向，技术+业务并重，保持灵活性 |

### 13.3 Prompt 要求

- AI 角色定位：**资深简历修改师**，根据诊断报告中的具体问题清单进行针对性修复
- 核心规则：只修改修复清单指出的问题，未指出的保持原样；不编造经历/技术栈/项目
- 输出完整的优化后简历，包括所有已修复和未改动的部分
- 个人信息（姓名、联系方式、教育背景）保持不变
- 根据 version 场景（A/B/C）调整优化侧重点

### 13.4 修复清单格式

前端从诊断结果提取 P0/P1 项，构建 fix_list：

```json
[
  {
    "dimension": "经验说服力",
    "priority": "P0",
    "issue": "负责日常开发工作，协助团队完成项目任务",
    "direction": "用STAR法则重构：通过XX手段解决XX问题，使XX指标提升XX%"
  }
]
```

---

## 14. 流式输出规范（SSE）

### 14.1 输出格式

优化使用 `text/event-stream`（Server-Sent Events）协议：

```
event: heartbeat
data: {}

data: {"event":"chunk","optimized_text":"个人信息\\n"}

data: {"event":"chunk","optimized_text":"张三 | 手机: 138xxxx8888\\n"}

data: {"event":"done","optimize_remain":0}
```

### 14.2 SSE 事件类型

| event | data 格式 | 说明 |
|-------|----------|------|
| heartbeat | `{}` | 30s 无输出时发送，保持连接 |
| chunk | `{"event":"chunk","optimized_text":"..."}` | AI 输出的文本片段 |
| done | `{"event":"done","optimize_remain":N}` | 优化完成，包含剩余次数 |
| error | `{"event":"error","message":"...","code":...}` | 优化失败 |

### 14.3 响应头

```
Cache-Control: no-cache, no-store, must-revalidate
Pragma: no-cache
Expires: 0
Connection: keep-alive
Content-Type: text/event-stream
```

### 14.4 前端 SSE 消费

[api.js:520-671](../resume-ai/resume_web/static/js/api.js#L520-L671) `optimizeResumeStream()`：

```
1. fetch(url, {method:'POST', headers:{Authorization, 'Content-Type'}, body:JSON.stringify({...stream:true})})
2. 检查 response.ok → 失败抛异常
3. const reader = response.body.getReader()
4. const decoder = new TextDecoder()
5. 循环读取：
   ├─ reader.read() → {done, value}
   ├─ done=true → 退出
   ├─ 解码 value → 按 \\n\\n 分割事件
   ├─ 解析每行 data: → JSON.parse()
   ├─ event=chunk → onChunk(chunk.optimized_text)
   ├─ event=done → onComplete(done.optimize_remain)
   └─ event=error → onError(error.message)
```

### 14.5 前端渲染优化

- **防抖渲染**：16ms 去抖窗口，防止快速 chunk 导致过多 DOM 重绘
- **打字光标**：渲染时在末尾添加 `.typing-cursor` span，完成时移除
- **格式化**：标题（以`：`结尾）加粗、列表项（`-`/`•`）缩进、JSON 对象代码块渲染
- **自动重试**：`optimizeWithRetry()` 最多重试 3 次，间隔递增（2s → 4s → 6s）

---

## 15. 次数扣减规范

### 15.1 扣减 SQL

```sql
-- [services/resume.py:398-402] _deduct_quota()
UPDATE members
SET optimize_remain = optimize_remain - 1,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE openid = ? AND optimize_remain > 0 AND version = ?
```

### 15.2 扣减时机（流式路径的关键设计）

```
AI 调用前：不扣减
  ↓
第一个 AI chunk 到达（AI 确认可用）
  ↓
★ 此时才扣减次数（确保 AI 服务正常）
  ↓
后续 chunk 正常推送
```

> 这样设计避免了 AI 调用失败时用户次数被误扣的问题。如果 AI 返回空内容（无 chunk），次数不会被扣减。

### 15.3 付费用户次数来源

| 来源 | 说明 |
|------|------|
| 新用户注册 | optimize_remain = 0（不赠送优化次数） |
| 购买套餐 | optimize_remain += 套餐优化次数 |
| 每次优化成功 | optimize_remain -= 1 |

---

## 16. API 接口规范

### 16.1 POST /resume/optimize

**认证**：需要 JWT

**请求体**：
```json
{
  "resume_text": "张三 | 手机: 138xxxx8888...",
  "version": "A",
  "stream": true,
  "job_description": "Java开发工程师，3年经验...",
  "fix_list": [
    {"dimension": "经验说服力", "priority": "P0", "issue": "...", "direction": "..."}
  ]
}
```

**Pydantic 模型**（[models.py:28-33](../resume-ai/resume_api/models.py#L28-L33)）：
```python
class OptimizeRequest(BaseModel):
    resume_text: str = Field(..., max_length=10000)
    version: str = Field(..., description="只接受A/B/C（大小写均可）")
    stream: bool = Field(default=False, description="是否流式输出")
    job_description: Optional[str] = Field(default=None, max_length=1000, description="岗位描述")
    fix_list: Optional[list] = Field(default=None, description="诊断修复清单")
```

**字段约束**：
| 字段 | 约束 | 必填 |
|------|------|------|
| `resume_text` | ≤10000 字符，非空，无 XSS | ✅ |
| `version` | 只接受 A/B/C（大小写均可） | ✅ |
| `stream` | true/false，默认 false | ❌ |

### 16.2 流式响应（stream=true）

**Content-Type**：`text/event-stream`

**响应流示例**：
```
data: {"event":"chunk","optimized_text":"个人信息\\n"}

data: {"event":"chunk","optimized_text":"张三 | 手机: 138xxxx8888 | 邮箱: zhangsan@example.com\\n"}

...

data: {"event":"done","optimize_remain":3}
```

### 16.3 同步响应（stream=false）

**HTTP 200**：
```json
{
  "code": 200,
  "message": "优化成功",
  "data": {
    "optimized_text": "个人信息\\n张三 | 手机: 138xxxx8888...",
    "optimize_remain": 3
  }
}
```

### 16.4 错误响应

| 场景 | HTTP | message |
|------|------|---------|
| 简历文本为空 | 400 | "简历文本不能为空" |
| 简历包含 XSS | 400 | "简历文本包含不安全内容" |
| 无效版本（非A/B/C） | 400 | "无效的优化版本，支持的版本: A, B, C" |
| 优化次数不足 | 400 | "优化次数不足" |
| 有 10 分钟内 pending 订单 | 400 | "支付处理中，请稍后再试" |
| 未提供 token | 401 | "未提供认证令牌" |
| token 无效 | 401 | "认证失败：JWTError" |
| 会员不存在 | 404 | "会员不存在" |
| AI 服务超时 | 504 | "AI优化服务响应超时，请稍后重试" |

---

## 17. 前端交互规范

### 17.1 优化发起

[main.js:1089-1197](../resume-ai/resume_web/static/js/main.js#L1089-L1197) `startOptimization()`：

```
1. 从 sessionStorage 获取 resumeText + version
2. 调用 API:
   optimizeResumeStream(
     resumeText, version,
     onChunk: formatAndRenderChunk() → 实时更新 DOM
     onComplete: 移除光标 + 启用下载/复制按钮
     onError: 显示错误 + 恢复按钮
   )
```

### 17.2 优化前次数检查

[main.js:1031-1088](../resume-ai/resume_web/static/js/main.js#L1031-L1088)：

```
点击"优化"按钮时：
  → getMemberInfo() 检查 optimize_remain
  → > 0：继续流程，跳转 optimization.html
  → ≤ 0：跳转 payment.html?from=optimize
```

### 17.3 优化结果页（optimization.html）

- **实时渲染**：流式输出逐字显示在 `#optimizedContent` 区域
- **下载按钮**：将优化文本保存为 `.txt` 文件下载
- **复制按钮**：`navigator.clipboard.writeText()` 复制全文
- **返回按钮**：跳转回 diagnose.html
- **升级套餐**：跳转 payment.html

### 17.4 自动重试

[main.js:1199-1273](../resume-ai/resume_web/static/js/main.js#L1199-L1273) `optimizeWithRetry()`：

- 最多重试 3 次
- 间隔：2s → 4s → 6s
- 遇到可重试错误（网络错误、超时）→ 自动重试
- 非可重试错误（4xx 客户端错误）→ 不重试，直接报错

---

## 18. 响应数据格式

### 18.1 同步响应 `data` 结构

```typescript
interface OptimizeData {
  optimized_text: string;    // 优化后的完整简历文本
  optimize_remain: number;   // 剩余优化次数
}
```

### 18.2 SSE chunk 格式

```typescript
interface ChunkEvent {
  event: "chunk";
  optimized_text: string;    // 文本片段（增量）
}

interface DoneEvent {
  event: "done";
  optimize_remain: number;   // 剩余优化次数
}

interface ErrorEvent {
  event: "error";
  message: string;           // 错误描述
  code?: number;             // 错误码
}
```

### 18.3 兼容性

前端同时支持两种 SSE 格式：
- 标准格式：`data: {"event":"chunk","optimized_text":"..."}`
- 旧格式（无 event 字段）：直接使用 `data.optimized_text` / `data.content` / `data.text` / `data.chunk`

---

## 19. 异常处理规范

### 19.1 流式异常处理

| 场景 | SSE 事件 | 次数扣减 |
|------|---------|---------|
| AI 返回空内容 | `{event:"error", message:"AI优化服务返回空内容"}` | 不扣减 |
| AI 调用异常 | `{event:"error", message:..., code:...}` | 不扣减 |
| 数据库扣减失败 | `{event:"error", ...}` | 已尝试扣减 |
| 网络断开 | 流自然终止 | — |

### 19.2 扣减保护

- **AI 失败保护**：第一个 chunk 到达后才扣减次数（流式路径）
- **乐观锁保护**：`UPDATE ... WHERE version=?` 防止并发重复扣减
- **事务回滚**：扣减失败 → ROLLBACK → 次数恢复

### 19.3 超时处理

| 操作 | 超时 | 处理 |
|------|------|------|
| AI 响应 | 180s | 前端 ReadableStream 超时 → 自动重试 |
| 数据库连接 | 10s | aiomysql 连接池超时 → 抛异常 |
| SSE 心跳 | 30s | 服务端发送 keepalive → 保持连接 |

---

## 20. 验证清单

### 20.1 正常流程（流式）

- [ ] 选择版本 A → 流式输出优化文本 → 内容完整
- [ ] 选择版本 B → 流式输出优化文本 → 内容完整
- [ ] 选择版本 C → 流式输出优化文本 → 内容完整
- [ ] 小写版本（a/b/c）→ 验证通过，正常优化
- [ ] `optimize_remain` 正确扣减 1 次
- [ ] SSE done 事件包含正确的 `optimize_remain`
- [ ] 前端实时渲染流式文本（打字效果）
- [ ] 下载按钮可正常下载 .txt 文件
- [ ] 复制按钮可正常复制全文到剪贴板
- [ ] 心跳正常发送（AI 输出间隔超过 30s 时）

### 20.2 正常流程（同步）

- [ ] stream=false → 同步返回完整优化文本
- [ ] 返回格式为 `{code:200, data:{optimized_text, optimize_remain}}`
- [ ] `optimize_remain` 正确扣减

### 20.3 异常处理

- [ ] 优化次数为 0 → HTTP 400 "优化次数不足"
- [ ] 有 pending 订单时 → HTTP 400 "支付处理中，请稍后再试"
- [ ] 无效版本（D/X）→ HTTP 400 "无效的优化版本"
- [ ] 简历文本为空 → HTTP 400 "简历文本不能为空"
- [ ] 简历包含 XSS → HTTP 400 "简历文本包含不安全内容"
- [ ] 无 token → HTTP 401
- [ ] 无效 token → HTTP 401
- [ ] 会员不存在 → HTTP 404
- [ ] AI 返回空内容 → SSE error 事件（次数不扣减）
- [ ] AI 超时 → HTTP 504
- [ ] AI 调用中网络断开 → 流终止，前端提示
- [ ] 版本冲突 → HTTP 409 "数据已被修改，请重试"

### 20.4 页面权限

- [ ] 无登录访问 optimization.html → 重定向到 index.html
- [ ] token 过期访问 optimization.html → 清除 token → 重定向
- [ ] 直接从 URL 访问（无 sessionStorage 数据）→ 提示过期 → 重定向

### 20.5 安全检查

- [ ] XSS 检测 → HTTP 400
- [ ] version 参数白名单校验（不在 A/B/C 中 → 拒绝）
- [ ] openid 由 JWT 提取（非前端传入）
- [ ] 日志中 openid 脱敏
- [ ] 日志中简历文本只记录长度
