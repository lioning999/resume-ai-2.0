# AI简历项目 - Claude Code 配置

## 项目概述
AI简历生成与管理应用，支持微信登录、支付、使用次数统计功能。

## AI 行为准则

**Tradeoff:** 以下准则偏向谨慎而非速度。对简单任务可灵活判断。

### 1. 先思考再编码

**不假设，不隐藏困惑，暴露权衡。**

实施前：
- 明确陈述假设。如果不确定，就问。
- 如果存在多种解释，呈现出来 — 不要默默选择。
- 如果有更简单的方式，说出来。必要时反驳需求。
- 如果某事不清楚，停下来。说出哪里令人困惑。然后问。

### 2. 简单至上

**最少代码解决问题。不写推测性代码。**

- 不添加需求之外的功能。
- 不为一次性代码创建抽象层。
- 不添加未被要求的"灵活性"或"可配置性"。
- 不为不可能发生的场景添加错误处理。
- 如果写了 200 行但 50 行能搞定，重写。

自问："资深工程师会说这过度设计吗？" 如果是，简化。

### 3. 手术式修改

**只动必须改的。只清理自己的烂摊子。**

编辑已有代码时：
- 不要"改进"相邻代码、注释或格式。
- 不要重构没坏的东西。
- 匹配现有风格，即使你有不同做法。
- 如果注意到无关的死代码，指出它 — 不要删。

当你的改动产生孤立的代码时：
- 删除因你的改动而不再使用的 import/变量/函数。
- 不要删除已存在的死代码，除非被要求。

检验标准：每一行改动都应直接追溯到用户的需求。

### 4. 目标驱动执行

**定义成功标准。循环直到验证通过。**

将任务转化为可验证的目标：
- "添加验证" → "先为无效输入写测试，然后让测试通过"
- "修复 bug" → "先写一个能复现的测试，然后让测试通过"
- "重构 X" → "确保前后测试都通过"

多步骤任务，列出简要计划：
```
1. [步骤] → 验证: [检查项]
2. [步骤] → 验证: [检查项]
3. [步骤] → 验证: [检查项]
```

强成功标准让你能独立循环推进；弱标准（"能跑就行"）则需要不断澄清。

---

**这些准则生效的标志：** diff 中不必要的改动减少，因过度设计而重写的次数减少，澄清问题出现在实施之前而非出错之后。

## 目录结构

```
RESUME/
├── .claude/                       # Claude Code 配置
├── .vscode/
├── docs/                          # 项目文档
├── resume-ai/
│   ├── resume_api/                # Python 后端（FastAPI）
│   │   ├── CLAUDE.md              # 唯一架构约束文件（72行）
│   │   ├── main.py                # 应用入口
│   │   ├── config.py              # 环境变量配置
│   │   ├── models.py              # Pydantic 模型
│   │   ├── middleware.py           # JWT 中间件
│   │   ├── database.py            # 连接池 + schema
│   │   ├── routes/                # 路由层：参数校验 + 响应格式化
│   │   │   ├── auth.py
│   │   │   ├── resume.py
│   │   │   └── payment.py
│   │   ├── services/              # 服务层：业务逻辑 + DB + 第三方API
│   │   │   ├── auth.py
│   │   │   ├── resume.py
│   │   │   └── payment.py
│   │   ├── prompts/               # AI 提示词（纯文本）
│   │   ├── utils/                 # 纯工具函数
│   │   └── cert/                  # 微信支付证书
│   └── resume_web/                # 前端静态页面
├── CLAUDE.md                      # 本文件
├── .gitignore
└── README.md
```

## 架构规则

技术约束集中在 [resume_api/CLAUDE.md](resume-ai/resume_api/CLAUDE.md)（原 7 个分散 CLAUDE.md 合并为 1 个，72 行）。

| 层级 | 文件 | 职责 |
|------|------|------|
| 路由层 | `routes/*.py` | 参数校验(Pydantic) + 调用service + 返回{code,data,message} |
| 服务层 | `services/*.py` | 业务逻辑 + DB操作 + 第三方API |
| 根级 | `models.py` `middleware.py` `database.py` `config.py` | 模型/认证/连接池/配置 |

## 文档查阅规则

resume_api/CLAUDE.md 是快速参考，覆盖日常约束。以下场景 AI **必须先读完整文档再动手**：

| 场景 | 必读文档 |
|------|---------|
| 新增/修改 API 接口 | [docs/开发-API接口规范.md](docs/开发-API接口规范.md) |
| 修改文件上传/解析 | [docs/需求-简历上传.md](docs/需求-简历上传.md) |
| 修改AI诊断/优化/清洗逻辑 | [docs/需求-AI简历诊断.md](docs/需求-AI简历诊断.md) + [docs/需求-AI简历诊断与清洗优化设计文档.md](docs/需求-AI简历诊断与清洗优化设计文档.md) |
| 修改支付/订单逻辑 | [docs/需求-支付.md](docs/需求-支付.md) |
| 修改数据库表结构 | [docs/开发-数据库设计规范.md](docs/开发-数据库设计规范.md) |
| 修改认证/权限逻辑 | [docs/需求-JWT验证与页面权限.md](docs/需求-JWT验证与页面权限.md) |
| 修改登录流程 | [docs/需求-微信登录.md](docs/需求-微信登录.md) |
| 修改前端页面/状态管理 | [docs/开发-前端页面流程与状态管理文档.md](docs/开发-前端页面流程与状态管理文档.md) |
| 修改环境变量/配置 | [docs/开发-环境变量与配置说明文档.md](docs/开发-环境变量与配置说明文档.md) |
| 修改异常处理/错误码 | [docs/开发-异常处理与错误码规范文档.md](docs/开发-异常处理与错误码规范文档.md) |
| 架构调整 | [docs/开发-北极星宪法.md](docs/开发-北极星宪法.md) + [docs/开发-系统架构总览.md](docs/开发-系统架构总览.md) |
| 新功能开发 | [docs/开发-系统架构总览.md](docs/开发-系统架构总览.md) + [docs/需求-AI简历诊断.md](docs/需求-AI简历诊断.md) |
| 准备上线 | [docs/测试-上线前检查清单.md](docs/测试-上线前检查清单.md) |

遇到不确定的规范问题时，先去 docs/ 查，别猜。

## 全局安全规则

- API 密钥、Token、商户号等敏感信息一律从环境变量读取，禁止硬编码
- `.env` 文件不提交到 git，`.env.example` 可提交（不含真实值）
- 日志中禁止打印 openid、access_token、手机号等用户隐私
- 金额计算使用 `Decimal` 类型，禁止浮点数直接运算
- 用户身份从认证上下文获取，禁止前端传入 userId
- 回调接口必须验证签名，防止伪造请求

## 开发约定

- 后端 Python 代码放在 `resume-ai/resume_api/` 下
- 前端资源放在 `resume-ai/resume_web/` 下
- Python 遵循 PEP8，4 空格缩进，使用类型注解
- HTML/CSS/JS 使用 2 空格缩进，ES6+ 语法
- API 接口标准返回格式：`{"code": 200, "data": {...}, "message": "..."}`（4 个例外接口见 resume_api/CLAUDE.md）
- API 文档维护在 `docs/` 目录

## 构建与运行

### 后端
```bash
cd resume-ai/resume_api
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### 前端
```bash
cd resume-ai/resume_web
python -m http.server 8080
```

## 测试

### 自动化测试脚本

`resume-ai/resume_api/tests/` 目录下的 Python 测试脚本，修改对应模块后必须运行：

| 测试文件 | 覆盖范围 | 运行命令 |
|---------|---------|---------|
| `tests/test_clean.py` | 简历清洗正则（C-01~C-06） | `python tests/test_clean.py` |
| `tests/test_auth.py` | 认证接口 | `pytest tests/test_auth.py -v` |
| `tests/conftest.py` | pytest 公共 fixture | — |

### 文档中的测试清单

| 文档 | 内容 | 何时使用 |
|------|------|---------|
| [docs/测试-功能测试清单.md](docs/测试-功能测试清单.md) | 模块化手工测试清单（环境→认证→上传→诊断→优化→支付→前端→清洗→诊断v3→优化v3） | 完整功能回归测试 |
| [docs/测试-上线前检查清单.md](docs/测试-上线前检查清单.md) | 生产上线前测试代码清理 + 代码改动验证 | 准备上线时 |

### 测试约定

- 新增功能必须在 `tests/` 目录下添加对应测试脚本
- 修改清洗/诊断/优化逻辑后，按设计文档第9章逐项验证
- 手工测试以 `docs/测试-功能测试清单.md` 为准，填表记录结果

- feat: 新功能 / fix: 修复 / docs: 文档 / style: 格式
- refactor: 重构 / test: 测试 / chore: 构建

## Claude Code 技能

3 个 superpowers 技能由全局插件提供（`C:\Users\a\.claude\plugins\`），所有项目通用，**不在本项目中存储**：
- `brainstorming` — 需求分析和方案设计
- `test-driven-development` — 测试驱动开发
- `writing-plans` — 任务拆解和计划制定
