# Claude AI 编程全家桶安装手册（每步验证版）

---

## 目录规划

统一安装到 `D:\AI_Tools`，结构如下：

```
D:\AI_Tools
├── bun           # Bun 运行时
├── cc-switch     # 模型切换器
└── scripts       # 启动脚本
```

---

## 第一阶段：基础环境（耗时约 10 分钟）

### 1.1 安装 Node.js（v18+）

Node.js 是运行 AI 编程工具的 JavaScript 运行时。

**安装步骤**：

1. 访问 https://nodejs.org/
2. 点击左侧绿色 LTS 按钮下载安装包
3. 双击运行，一路点击 "Next"，保持默认选项完成安装

**✅ 验证**：

打开 PowerShell（Win + X → Windows PowerShell / 终端），输入：

```powershell
node -v
```

**成功标志**：显示 `v18.x.x` 或 `v20.x.x`

---

### 1.2 安装 Git

Git 用于从 GitHub 下载和管理代码。

**安装步骤**：

1. 访问 https://git-scm.com/
2. 下载 Windows 版本安装包
3. 双击运行，一路点击 "Next"，保持默认选项完成安装

**✅ 验证**：

在 PowerShell 中输入：

```powershell
git --version
```

**成功标志**：显示 `git version 2.xx.x`

---

### 1.3 获取灵芽 API Key

灵芽是国内可用的 Claude API 代理服务，**必须**先获取 Key 才能使用。

**操作步骤**：

1. 访问 https://api.lingyaai.cn
2. 注册/登录账号
3. 进入"控制台" → "创建 Key"
4. 复制生成的密钥并妥善保存

**✅ 验证**：

**成功标志**：获得格式为 `sk-xxxx...` 的密钥字符串

---

## 第二阶段：Claude CLI（核心大脑）

### 2.1 安装 Claude Code CLI

**安装步骤**：

打开 PowerShell，执行以下任一命令：

```powershell
# 方式一：winget（推荐）
winget install Anthropic.ClaudeCode

# 方式二：直接安装脚本
irm https://claude.ai/install.ps1 | iex
```

**✅ 验证**：

关闭并重新打开 PowerShell，输入：

```powershell
claude --version
```

**成功标志**：显示 `2.x.x` 版本号

---

### 2.2 配置网络连接

将 API 地址和密钥配置为环境变量。

**配置步骤**：

在 PowerShell 中依次执行（替换 `<你的API密钥>` 为实际密钥）：

```powershell
$env:ANTHROPIC_BASE_URL = "https://api.lingyaai.cn"
$env:ANTHROPIC_AUTH_TOKEN = "<你的API密钥>"
```

> **永久配置**：建议将以上变量添加到系统环境变量中（见 [5.2 节](#52-环境变量配置)）。

**✅ 验证**：

在 PowerShell 中输入：

```powershell
claude
```

进入交互界面后输入 `你好`，收到 AI 回复后输入 `/exit` 退出。

**成功标志**：AI 正常回复你的消息

---

## 第三阶段：Bun 运行时

### 3.1 安装 Bun

Bun 是 claude-mem 记忆插件所需的 JavaScript 运行时。

**安装步骤**：

1. 下载 Bun：https://gh-proxy.com/https://github.com/oven-sh/bun/releases/latest/download/bun-windows-x64.zip
2. 解压后将文件夹重命名为 `bun`
3. 移动 `bun` 文件夹到 `D:\AI_Tools\bun\`
4. 添加环境变量：
   - `Win + R` → 输入 `sysdm.cpl` → 确定
   - 点击"高级"选项卡 → "环境变量"
   - 在"用户变量"中选中 `Path` → "编辑"
   - "新建" → 输入 `D:\AI_Tools\bun`
   - 点击"确定"保存

**✅ 验证**：

关闭并重新打开 PowerShell，输入：

```powershell
bun --version
```

**成功标志**：显示版本号（如 `1.x.x`）

---

## 第四阶段：claude-mem 记忆插件

### 4.1 安装 claude-mem

claude-mem 提供跨会话的持久记忆功能，是项目的核心插件。

**安装步骤**：

在 PowerShell 中执行：

```powershell
npx claude-mem install
```

**✅ 验证**：

**成功标志**：命令执行无报错，控制台显示安装完成

---

### 4.2 启动记忆服务

**启动方式**（任选其一）：

```powershell
# 方式一：通过 Claude Code 启动（推荐）
claude

# 方式二：通过 npm 启动
npm run worker:start
```

**✅ 验证**：

**成功标志**：控制台显示 `Worker started on port 37777`

> **重要**：此窗口必须保持运行（可最小化），关闭窗口会导致 claude-mem 失忆。

---

## 第五阶段：Superpowers 技能库

### 5.1 安装 Superpowers

Superpowers 提供 TDD、调试、代码审查等技能套装。

**安装步骤**：

在 Claude Code 对话窗口中依次执行：

```
# 1. 添加市场源
/plugin marketplace add obra/superpowers-marketplace

# 2. 安装插件
/plugin install superpowers@superpowers-marketplace

# 3. 验证安装
/help
```

**✅ 验证**：

输入 `/help` 后，检查是否出现以下技能：

| 技能 | 触发示例 | 用途 |
|------|---------|------|
| Brainstorming | `/superpowers:brainstorm 帮我设计一个支付系统` | 需求分析和方案设计 |
| Writing Plans | `use writing-plans 把这个功能拆分成具体任务` | 任务拆解和计划制定 |
| TDD | `use test-driven-development 实现这个算法` | 测试驱动开发 |
| Debugging | `use systematic-debugging 为什么这个接口报错500？` | 系统化调试排查 |
| Code Review | `use requesting-code-review 检查当前的修改` | 代码质量审查 |

**成功标志**：`/help` 输出中包含上述技能命令

---

## 第六阶段：VS Code 集成配置

### 6.1 Claude Code 插件全局配置

**文件路径**：`C:\Users\<用户名>\.claude\settings.json`

```json
{
  "enabledPlugins": {
    "claude-mem@thedotmack": true,
    "superpowers@superpowers-marketplace": true,
    "superpowers@claude-plugins-official": true
  },
  "extraKnownMarketplaces": {
    "thedotmack": {
      "source": {
        "source": "github",
        "repo": "thedotmack/claude-mem"
      }
    },
    "superpowers-marketplace": {
      "source": {
        "source": "github",
        "repo": "obra/superpowers-marketplace"
      }
    }
  },
  "autoUpdatesChannel": "latest",
  "theme": "dark"
}
```

**✅ 验证**：

重启 VS Code，插件应正常加载，无报错信息。

---

### 6.2 环境变量配置

**操作步骤**：

1. VS Code 按 `Ctrl + Shift + P` → 输入 `Preferences: Open User Settings (JSON)` → 回车
2. 在打开的 `settings.json` 中添加以下配置：

```json
{
  "claudeCode.modelSwitcher": "cc-switch",
  "claudeCode.preferredLocation": "panel",
  "claudeCode.environmentVariables": [
    {
      "name": "ANTHROPIC_BASE_URL",
      "value": "https://api.deepseek.com/anthropic"
    },
    {
      "name": "ANTHROPIC_AUTH_TOKEN",
      "value": "<你的API密钥>"
    },
    {
      "name": "ANTHROPIC_MODEL",
      "value": "deepseek-v4-flash"
    },
    {
      "name": "ANTHROPIC_DEFAULT_SONNET_MODEL",
      "value": "deepseek-v4-pro"
    },
    {
      "name": "ANTHROPIC_DEFAULT_OPUS_MODEL",
      "value": "deepseek-v4-pro"
    },
    {
      "name": "CLAUDE_CODE_DISABLE_LOGIN_PROMPT",
      "value": "1"
    },
    {
      "name": "CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS",
      "value": "1"
    },
    {
      "name": "API_TIMEOUT_MS",
      "value": "300000"
    }
  ]
}
```

> `ANTHROPIC_AUTH_TOKEN` 替换为你的实际 DeepSeek API Key。

**✅ 验证**：

在 VS Code 的 Claude Code 对话中输入 `/model`，确认能看到技能列表且无网络错误。

---

### 6.3 配置项说明

| 配置项 | 作用 | 所属文件 |
|-------|------|---------|
| `enabledPlugins` | 控制启用的插件 | `C:\Users\<用户名>\.claude\settings.json` |
| `extraKnownMarketplaces` | 注册第三方插件市场 | `C:\Users\<用户名>\.claude\settings.json` |
| `autoUpdatesChannel` | 自动更新渠道 | `C:\Users\<用户名>\.claude\settings.json` |
| `theme` | 界面主题 | `C:\Users\<用户名>\.claude\settings.json` |
| `environmentVariables` | API 密钥、模型等环境变量 | VS Code `settings.json`（全局） |
| `modelSwitcher` | 模型切换工具 | VS Code `settings.json`（全局） |
| `preferredLocation` | Claude Code 面板位置 | VS Code `settings.json`（全局） |

---

## 第七阶段：cc-switch 模型切换器（可选）

### 7.1 配置 DeepSeek 通道

创建或编辑 `C:\Users\<用户名>\.claude\settings.json`，添加以下配置：

```json
{
  "env": {
    "ANTHROPIC_BASE_URL": "https://api.deepseek.com/anthropic",
    "ANTHROPIC_AUTH_TOKEN": "<你的API密钥>",
    "ANTHROPIC_MODEL": "deepseek-v4-pro",
    "ANTHROPIC_DEFAULT_HAIKU_MODEL": "deepseek-v4-flash",
    "ANTHROPIC_DEFAULT_SONNET_MODEL": "deepseek-v4-pro",
    "ANTHROPIC_DEFAULT_OPUS_MODEL": "deepseek-v4-pro",
    "ANTHROPIC_REASONING_MODEL": "deepseek-v4-pro"
  },
  "enabledPlugins": {
    "claude-mem@thedotmack": true,
    "superpowers@superpowers-marketplace": true,
    "superpowers@claude-plugins-official": true
  },
  "extraKnownMarketplaces": {
    "thedotmack": {
      "source": {
        "source": "github",
        "repo": "thedotmack/claude-mem"
      }
    },
    "superpowers-marketplace": {
      "source": {
        "source": "github",
        "repo": "obra/superpowers-marketplace"
      }
    }
  },
  "autoUpdatesChannel": "latest",
  "theme": "dark",
  "model": "haiku"
}
```

**✅ 验证**：

重启 VS Code 后，在 Claude Code 中输入 `/model`。

**成功标志**：看到 `deepseek-v4-pro` 和 `deepseek-v4-flash` 等模型选项

---

## 快捷参考：VS Code 设置位置

| 方式 | 操作 | 打开的文件 | 生效范围 |
|------|------|-----------|---------|
| 命令面板 | `Ctrl+Shift+P` → `Preferences: Open User Settings (JSON)` | 用户全局设置 | **全局**（推荐，API Key 应全局生效） |
| 设置界面 | `Ctrl+,` → 搜索 "Claude" → 在 settings.json 中编辑 | 扩展设置 | 全局或项目均可 |

---

## 故障排查

| 症状 | 可能原因 | 解决方法 |
|------|---------|---------|
| `claude` 命令无法识别 | 未安装或 PATH 未生效 | 重启终端，或重装 Claude CLI |
| 连接 API 超时 | 网络不通或 Key 错误 | 检查 `ANTHROPIC_BASE_URL` 是否可访问，确认 `ANTHROPIC_AUTH_TOKEN` 正确 |
| claude-mem 无记忆 | Worker 未运行 | 确认端口 37777 的 bun 进程在运行 |
| 技能列表为空 | 插件未加载 | 检查 `enabledPlugins` 配置，执行 `/plugin install` |
| VS Code 中无法使用 Claude | environmentVariables 未生效 | 确认已添加到用户全局 `settings.json`，重启 VS Code |
