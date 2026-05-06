# Claude Code 技能清单总览

## Superpowers 技能（9个）

| 名称 | 所属 | 作用 | 场景 | 必要性 |
|------|------|------|------|--------|
| `brainstorming` | superpowers-marketplace / claude-plugins-official | 需求分析、方案设计，防止直接跳入编码 | 创建新功能、添加组件、修改行为前 | 🔴 必用 |
| `test-driven-development` | superpowers-marketplace / claude-plugins-official | 测试驱动开发：先写测试→测试失败→写代码→测试通过→重构 | 任何功能实现或 bug 修复前 | 🔴 必用 |
| `writing-plans` | superpowers-marketplace / claude-plugins-official | 将有规格的多步骤任务拆解为可执行计划 | 有 spec/需求后、动手写代码前 | 🔴 必用 |
| `using-superpowers` | claude-plugins-official | 技能发现和使用规则，要求 Skill 调用优先于任何响应 | 每次对话开始时自动触发 | 🔴 必用 |
| `systematic-debugging` | claude-plugins-official | 系统化调试方法论：复现→根因→修复→验证 | 遇到 bug、测试失败、异常行为时 | 🟡 常用 |
| `verification-before-completion` | claude-plugins-official | 声明完成前强制运行验证命令 | 声称工作完成、通过或修复前 | 🟡 常用 |
| `requesting-code-review` | claude-plugins-official | 请求代码审查，验证工作符合需求 | 完成任务、实现主要功能、合并前 | 🟡 常用 |
| `finishing-a-development-branch` | claude-plugins-official | 开发完成后引导合并/PR/清理决策 | 实现完成、测试通过后 | 🟢 按需 |
| `receiving-code-review` | claude-plugins-official | 接收代码审查反馈后的处理流程 | 收到审查意见、反馈不清晰时 | 🟢 按需 |



## claude-mem 技能（2个）

| 名称 | 所属 | 作用 | 场景 | 必要性 |
|------|------|------|------|--------|
| `mem-search` | claude-mem | 搜索跨会话持久记忆数据库 | "上次怎么解决的？""之前方案是什么？" | 🟡 常用 |
| `smart-explore` | claude-mem | 基于 AST 的令牌优化代码结构搜索 | 理解代码结构、查找函数、高效探索 | 🟡 常用 |


## Claude 官方前端技能（1个）

| 名称 | 所属 | 作用 | 场景 | 必要性 |
|------|------|------|------|--------|
| `frontend-design` | claude-plugins-official | 创建风格独特的生产级前端界面，避免"AI 味"审美 | 构建 web 组件、页面或应用 | 🟢 按需 |

## Claude Code 内置技能（10个）

| 名称 | 作用 | 场景 | 必要性 |
|------|------|------|--------|
| `update-config` | 配置 settings.json（Hook/权限/环境变量） | 修改自动化行为或权限配置时 | 🟢 按需 |
| `keybindings-help` | 自定义键盘快捷键 | 修改快捷键绑定时 | 🟢 按需 |
| `simplify` | 审查已修改代码的复用性、质量和效率 | 代码完成后自查 | 🟢 按需 |
| `fewer-permission-prompts` | 扫描对话记录生成权限白名单 | 减少权限弹窗 | 🟢 按需 |
| `loop` | 定时循环执行命令 | 定时监控/轮询 | 🟢 按需 |
| `schedule` | 创建/管理 cron 定时远程代理 | 定时自动任务 | 🟢 按需 |
| `claude-api` | 构建和调试 Claude API / Anthropic SDK 应用 | 开发 AI 应用时 | 🟢 按需 |
| `init` | 初始化项目 CLAUDE.md | 新项目初始化 | 🟢 按需 |
| `review` | 审查 Pull Request | 审查 PR | 🟢 按需 |
| `security-review` | 当前分支待提交更改的安全审查 | 提交前安全检查 | 🟢 按需 |

---

**必要性说明**：🔴 必用（流程自动触发）| 🟡 常用（日常开发高频使用）| 🟢 按需（特定场景触发）

> **注意**：`superpowers-marketplace` 的 brainstorming / test-driven-development / writing-plans 与 `claude-plugins-official` 中同名技能重叠，实际使用时以官方版为准。已弃用的 `superpowers:brainstorm`、`superpowers:execute-plan`、`superpowers:write-plan` 已不再加载。
