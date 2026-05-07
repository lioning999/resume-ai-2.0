# AI简历诊断与清洗优化设计文档

> 版本：v2.2 | 日期：2026-05-04 | 状态：已实施

---

## 一、问题背景

### 1.1 旧诊断设计缺陷

| 问题 | 说明 |
|------|------|
| 角色偏学术 | "高校就业指导专家"不反映真实招聘流程 |
| 维度偏格式 | 5个维度中有3个涉及格式/排版/基本信息检查，用户无感 |
| 建议太泛 | "用数据突出个人贡献"——用户不知道改哪句 |
| 无优先级 | 漏手机号和措辞优化同为"待提升"，用户不知先改哪个 |
| 无原文引用 | AI评价了某段话但用户不知道是哪段 |
| 无关键词分析 | 没有告诉用户JD要求的关键词在简历中出现了哪些、缺失哪些 |

### 1.2 简历清洗问题

`file_utils.py` 正则 `[^一-龥a-zA-Z0-9\.,;:!?\(\)\-\n]` 会把白名单外的字符全部删除：

| 被删字符 | 导致的问题 |
|---------|-----------|
| `@` | `zhangsan@example.com` → `zhangsanexample.com` |
| `/` | `https://github.com` → `https:github.com` |
| `#` `+` `_` `%` `&` `=` | URL/参数/路径被截断 |
| 空格 | 中英文之间粘连 |

AI 拿到被破坏的文本后，会误判"邮箱格式错误""缺少链接"，产生噪音诊断。

---

## 二、诊断维度重新设计

### 2.1 核心原则

> **诊断聚焦用户真正关心的问题，而非格式挑错。**
>
> 姓名、电话、排版、字体——这些用户自己能检查，不需要 AI 浪费 token 去分析。

### 2.2 5维度设计（用户心理 → HR视角）

| # | 优先级 | 用户心理 | HR视角 | 维度名称 |
|---|--------|---------|--------|---------|
| 1 | **P0** | 我的技能和JD匹配吗？缺什么关键技能？ | 这人能不能干这活？技能对口吗？ | 技能匹配度 |
| 2 | **P0** | 我的经历写得有说服力吗？能打动面试官吗？ | 他做过什么？做出过什么成果？ | 经验说服力 |
| 3 | **P0** | 我的求职方向/业务理解对不对？ | 求职方向对不对？投后端写前端直接扔 | 业务契合度 |
| 4 | **P1** | 简历漏了什么重要模块没有写？ | 有没有明显信息缺口？ | 内容完整性 |
| 5 | **P1** | 我和其他候选人比有什么独特优势？ | 200份简历里我为什么选他？ | 竞争力差异化 |

### 2.3 维度说明

**P0 — 技能匹配度**
- 从 JD 提取核心技能/工具/框架要求
- 检查简历中对应技能的出现情况和深度
- 区分"提到过"vs"深度掌握"（如"了解Python" vs "用Python开发过项目"）
- 输出：匹配的技能列表 + 缺失的技能列表 + 匹配质量判断

**P0 — 经验说服力**
- 检查项目/实习/工作经历的描述质量
- 是否用数据/结果支撑？是否有具体贡献而非"负责日常开发"？
- 是否体现技术深度和解决问题的过程？
- 输出：具体有问题的原文引用 + STAR重构建议

**P0 — 业务契合度**
- 求职方向是否与JD一致？（前端 vs 后端）
- 业务/行业背景是否相关？（电商 vs 金融 vs 企业服务）
- 技术栈是否匹配岗位级别？（初级 vs 高级 vs 架构师）
- 输出：定位偏差警告 + 调整建议

**P1 — 内容完整性**
- JD要求的必要模块是否齐全？（项目经验、实习经历、教育背景等）
- 是否缺少对面试有帮助的加分项？（GitHub、技术博客、开源贡献）
- 注意：这里不检查姓名/电话/邮箱这种基本项

**P1 — 竞争力差异化**
- 是否有独特的亮点？（奖项、证书、高影响力项目）
- 有无让简历在同类候选人中脱颖而出的要素？
- 输出：现有亮点梳理 + 可补充的差异化方向

### 2.4 砍掉的维度和理由

| 旧维度 | 砍掉理由 |
|--------|---------|
| 基础信息完整性 | 姓名、电话、教育背景——用户不会错，AI检查浪费token |
| 格式规范与职业化 | "用动词开头""加粗标题"——对用户无实际价值 |
| 结构可解析性 | "ATS能否解析"——太技术化，用户不关心 |

---

## 三、诊断输出格式

### 3.1 JSON结构

```json
{
  "matching_keywords": ["Python", "MySQL", "Flask"],
  "missing_keywords": ["Docker", "FastAPI", "Redis"],
  "dimensions": [
    {
      "name": "技能匹配度",
      "level": "优秀/合格/待提升",
      "priority": "P0/P1/P2",
      "issue_quote": "简历原文摘录或'简历中未找到[具体内容]'",
      "suggestion": "具体可操作的建议"
    }
  ],
  "overall": "待优化简历/合格简历/优秀简历",
  "summary": "总结核心问题和最关键改进方向"
}
```

### 3.2 字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| `matching_keywords` | string[] | JD要求且在简历中出现的技能关键词 |
| `missing_keywords` | string[] | JD要求但简历中未出现的关键词 |
| `dimensions[].name` | string | 维度名称 |
| `dimensions[].level` | string | 评级：优秀/合格/待提升 |
| `dimensions[].priority` | string | P0（硬伤）/ P1（弱项）/ P2（优化项） |
| `dimensions[].issue_quote` | string | 简历中具体的问题原文（10-40字），缺失写"简历中未找到[内容]" |
| `dimensions[].suggestion` | string | 学姐/学长口吻，具体可操作建议 |
| `overall` | string | 总评：待优化简历/合格简历/优秀简历 |
| `summary` | string | 1-2句话总结核心问题和改进方向 |

### 3.3 优先级定义

| 级别 | 含义 | 判断标准 |
|------|------|---------|
| **P0** | 硬伤，会导致直接淘汰 | 核心技能缺失、求职方向错误、JD关键要求不满足 |
| **P1** | 弱项，显著降低竞争力 | 经历描述缺乏说服力、缺少加分模块、无差异化亮点 |
| **P2** | 优化项，锦上添花 | 措辞可以更精准、某些描述可以更量化 |

---

## 四、提示词角色定位

### 4.1 新角色

```
你是一个ATS简历筛选系统模拟器，同时具备资深HR的专业判断视角。
模拟简历投递后的真实筛选过程，找出会导致被淘汰的硬伤和可以提升的弱项。
```

### 4.2 角色设计理由

- **ATS模拟器**：保证诊断从"机器筛选"视角出发，关注关键词、模块完整性等实战问题
- **HR专业视角**：保证诊断有业务理解深度，而非仅机械比关键词
- **"淘汰"而非"建议"**：用词的紧迫感让AI输出更具体的警告而非泛泛鼓励

---

## 五、简历清洗策略

### 5.1 清洗目标

简历清洗不是为了"把文本变干净"，而是为了**保留真实信息供AI准确诊断**。

- 清洗乱码：✅ 应该做
- 删除对诊断有意义的字符：❌ 不应该做
- 过度清洗导致AI误判：⚠️ 本末倒置

### 5.2 当前问题

`clean_resume_text()` 的正则（`file_utils.py`）删除了对诊断有价值的字符：

```python
# 当前（有问题）
cleaned = re.sub(r'[^一-龥a-zA-Z0-9\.,;:!?\(\)\-\n]', '', cleaned)
```

### 5.3 修正方案

**从白名单改为黑名单**：只删除已知的乱码/控制字符，保留其他所有可打印字符。

```python
# 修正后
cleaned = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]', '', cleaned)
```

这条只删除不可打印的控制字符。

**会被删除的（控制字符垃圾）：**

| 范围 | 字符 | 说明 |
|------|------|------|
| `\x00` | NULL | 空字符、二进制残留 |
| `\x01-\x08` | SOH ~ BS | 通讯控制字符 |
| `\x0b` | VT | 垂直制表符 |
| `\x0c` | FF | 换页符 |
| `\x0e-\x1f` | SO ~ US | 编码残留 |
| `\x7f-\x9f` | DEL ~ APC | 删除符 + 扩展控制字符 |

**会被保留的（之前被白名单误删的）：**

| 字符 | 用途 | 改前 | 改后 |
|------|------|------|------|
| `@` | 邮箱 `user@example.com` | ❌删 | ✅留 |
| `/` | URL `https://github.com` | ❌删 | ✅留 |
| `:` | URL协议 `https:` | ✅留 | ✅留 |
| `#` | 话题标签、URL锚点 | ❌删 | ✅留 |
| `+` | C++、电话号码 `+86` | ❌删 | ✅留 |
| `_` | 变量名 `user_name` | ❌删 | ✅留 |
| `%` | 百分比 `提升30%` | ❌删 | ✅留 |
| `&` | URL参数 `?a=1&b=2` | ❌删 | ✅留 |
| `=` | URL参数、等号 | ❌删 | ✅留 |
| `*` | 列表标记、通配符 | ❌删 | ✅留 |
| 空格 | 中英文分隔 | ❌删 | ✅留 |
| `'` `"` | 引号 | ❌删 | ✅留 |
| `~` `^` | 约等于、上标 | ❌删 | ✅留 |
| Tab | 缩进对齐 | ✅留 | ✅留 |
| 换行 | 段落分隔 | ✅留 | ✅留 |

### 5.4 清洗原则

| 原则 | 说明 |
|------|------|
| 只删乱码 | 控制字符、二进制残留、编码错误 |
| 保留语义 | 所有可打印字符全部保留 |
| 信任AI | AI自己会判断格式是否正确，不需要预处理 |
| 清洗日志 | 记录删掉的字符类型和数量，方便排查 |

---

## 六、AI简历优化设计

### 6.1 优化定位

优化 ≠ 重写。优化 = 根据诊断清单修复问题，保留用户原有内容。

**核心原则：**
- 诊断出问题的位置才改，没问题的保持原样
- 不编造经历、不改变原意
- 用户上传的简历是底稿，优化是打磨不是替换

### 6.2 三个输入缺一不可

| 输入 | 作用 | 来源 |
|------|------|------|
| 原简历 | 原材料（要改的东西） | sessionStorage `resumeText` |
| JD | 方向（往哪改） | sessionStorage `jobDescription` |
| 修复清单 | 清单（具体改什么位置） | sessionStorage `diagnoseResult` → 前端提取 P0/P1 |

### 6.3 数据流

```
前端 sessionStorage
  ├─ resumeText ──────────────┐
  ├─ jobDescription ──────────┤
  └─ diagnoseResult           │
       └─ extractFixList() ───┤
                              ▼
              POST /resume/optimize
              { resume_text, version, stream, job_description, fix_list }
                              │
                              ▼
              services/resume.py
              ├─ system prompt（角色 + 修复规则）
              ├─ job_description（目标方向）
              ├─ fix_list（修复清单）
              ├─ resume_text（原材料）
              └─ version（A/B/C场景）
                              │
                              ▼
              AI → 流式输出优化后完整简历
```

### 6.4 Version 从"风格"改为"场景"

| 版本 | 场景 | 优化侧重 |
|------|------|---------|
| A | 投技术研发岗 | 突出技术栈深度、项目难点、解决方案、性能指标 |
| B | 投产品/运营/管理 | 突出业务影响、团队协作、项目规模、增长数据 |
| C | 投混合岗/不确定方向 | 技术 + 业务并重，保持灵活性 |

### 6.5 修复清单格式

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

### 6.6 优化提示词角色

```
你是一位资深的简历修改师。你的任务是根据诊断报告中的具体问题清单，
对简历进行针对性修复和优化。你只修改问题清单中指出的内容，
没有指出的部分保持原样。你不编造经历，不改变用户的技术栈和项目经历。
```

### 6.7 提示词模板设计

优化提示词文件 `prompts/optimize.txt`，使用四个模板变量：

- `{{job_description}}` — 目标岗位描述
- `{{resume_text}}` — 原始简历文本
- `{{fix_list}}` — 修复清单（从诊断结果提取的 P0/P1 项）
- `{{version}}` — 优化场景（A/B/C）

提示词规则：
1. 只修改修复清单中指出的问题，没有指出的部分保持原样
2. 不编造经历、技术栈或项目，不添加用户未提及的内容
3. 原简历中的个人信息（姓名、联系方式、教育背景）保持不变
4. 输出完整的优化后简历，包括所有已修复和未改动的部分
5. 根据 version 场景（A/B/C）调整优化侧重点

### 6.8 前端 extractFixList 逻辑

```javascript
function extractFixList(diagnoseResult) {
  return diagnoseResult.dimensions
    .filter(d => d.priority === 'P0' || d.priority === 'P1')
    .map(d => ({
      dimension: d.name,
      priority: d.priority,
      issue: d.issue_quote || '',
      direction: d.suggestion || ''
    }));
}
```

只提取 P0 和 P1 级别的问题传给优化接口，P2 优化项不做自动修复。

---

## 七、修改计划（已全部实施）

### 工作流总览

```
清洗（file_utils.py）→ 诊断（diagnose.txt + 前端渲染）→ 优化（optimize.txt + models + services + routes + 前端）
```

### 7.1 清洗：正则修正 ✅

| 文件 | 改动 | 状态 |
|------|------|------|
| `utils/file_utils.py` | 修改 `clean_resume_text()` 正则：白名单 → 黑名单 | ✅ 已实施 |

### 7.2 诊断：提示词 + 前端 ✅

| 文件 | 改动 | 状态 |
|------|------|------|
| `prompts/diagnose.txt` | 重写为ATS模拟器，5维度+priority/issue_quote/keywords | ✅ 已实施 |
| `static/css/diagnosis.css` | priority-badge、issue-quote引用框、keyword-tag样式 | ✅ 已实施 |
| `diagnose.html` | matching_keywords / missing_keywords 展示区 | ✅ 已实施 |
| `static/js/pages/ (split into index/diagnose/optimization/payment + shared.js)` | 重写 `renderDiagnoseResult()` | ✅ 已实施 |

### 7.3 优化：全链路 ✅

| 文件 | 改动 | 状态 |
|------|------|------|
| `prompts/optimize.txt` | 优化提示词模板（STAR法则+防编造规则+4模板变量） | ✅ 已实施 |
| `models.py` | OptimizeRequest 新增 `job_description` 和 `fix_list` 字段 | ✅ 已实施 |
| `services/resume.py` | 3条代码路径全部支持4个模板变量替换 | ✅ 已实施（含bug修复） |
| `routes/resume.py` | 透传 `job_description` 和 `fix_list` | ✅ 已实施 |
| `static/js/pages/ (split into index/diagnose/optimization/payment + shared.js)` | 新增 `extractFixList()` + 保存 `jobDescription` 到 sessionStorage | ✅ 已实施（含bug修复） |

---

## 八、改动影响评估

| 改动 | 影响范围 | 状态 |
|------|---------|------|
| 清洗正则修正 | `utils/file_utils.py` | ✅ 已实施 |
| 诊断提示词重写 | `prompts/diagnose.txt` | ✅ 已实施 |
| 诊断前端渲染 | `diagnose.html` + `diagnosis.css` + `static/js/pages/ (已拆分)` | ✅ 已实施 |
| 优化提示词 | `prompts/optimize.txt` | ✅ 已实施 |
| OptimizeRequest 模型变更 | `models.py` | ✅ 已实施 |
| 优化服务更新（含流式/非流式模板变量修复） | `services/resume.py` | ✅ 已实施 |
| 优化路由透传 | `routes/resume.py` | ✅ 已实施 |
| 前端 fixList 提取 + jobDescription 保存修复 | `static/js/pages/ (已拆分)` | ✅ 已实施 |

---

## 九、测试要求

> 详细测试用例已移至 [测试-功能测试清单](测试-功能测试清单.md)：
> - **模块八**：清洗测试（C-01~C-06）
> - **模块九**：诊断v3提示词测试（D-01~D-10）
> - **模块十**：优化v3提示词测试（O-01~O-10）
> - **模块六 流程四**：v3 优化全链路集成测试（I-12~I-15）
>
> 上线前代码改动验证见 [测试-上线前检查清单](测试-上线前检查清单.md) 第五章。

---

## 十、参考文件

- 诊断提示词：`resume-ai/resume_api/prompts/diagnose.txt`
- 优化提示词：`resume-ai/resume_api/prompts/optimize.txt`
- 清洗代码：`resume-ai/resume_api/utils/file_utils.py` `clean_resume_text()`
- 请求模型：`resume-ai/resume_api/models.py`
- 简历路由：`resume-ai/resume_api/routes/resume.py`
- 简历服务：`resume-ai/resume_api/services/resume.py`
- 前端主逻辑：`resume-ai/resume_web/static/js/pages/ (split into index/diagnose/optimization/payment + shared.js)`
- 前端页面：`resume-ai/resume_web/diagnose.html`
