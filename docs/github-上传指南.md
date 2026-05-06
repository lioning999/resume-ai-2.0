# GitHub 上传指南 — AI简历项目

> 最后更新：2026-05-04 | 仓库：https://github.com/lioning999/resume.git
https://github.com/lioning999/resume/tree/refactor/flatten-architecture
---

## 一、环境配置（一次性）

### 1.1 Git 全局用户信息

```bash
git config --global user.name "lioning999"
git config --global user.email "lijinweidd@gmail.com"
```

验证配置：

```bash
git config --global --list | grep user
```

### 1.2 SSH 密钥生成

```bash
ssh-keygen -t ed25519 -C "lijinweidd@gmail.com" -f ~/.ssh/id_ed25519 -N ""
```

> **已生成密钥指纹**：`SHA256:74cBwvW105ey+17JCZ7VcEyUfevVXAhz1On13d3nU14`

### 1.3 添加公钥到 GitHub

1. 复制公钥内容：

```bash
cat ~/.ssh/id_ed25519.pub
```

公钥内容：
```
ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIAx6wHYKyjY9Xf8Jb3jc54CneEmzRugJo+hncuFxHR3+ lijinweidd@gmail.com
```

2. 浏览器打开 **https://github.com/settings/keys**
3. 点击 **「New SSH key」**
4. Title 填写：`Windows Dev Machine`（或任意标识）
5. Key 粘贴上面的公钥
6. 点击 **「Add SSH key」**

### 1.4 测试 SSH 连接

```bash
ssh -T git@github.com
```

成功应显示：`Hi lioning999! You've successfully authenticated...`

---

## 二、首次推送（本项目当前状态）

### 2.1 当前仓库状态

| 项目 | 值 |
|------|-----|
| 仓库地址 | `git@github.com:lioning999/resume.git` |
| 当前分支 | `refactor/flatten-architecture` |
| 远程 | `origin` → `https://github.com/lioning999/resume.git` |
| 状态 | 有大量未提交更改（重构+新增） |

### 2.2 切换远程为 SSH（推荐）

```bash
# 当前是 HTTPS，改用 SSH 免密推送
git remote set-url origin git@github.com:lioning999/resume.git
```

### 2.3 提交所有更改

```bash
cd d:/AI-Code/airesume/resume

# 1. 查看所有更改
git status

# 2. 添加所有更改（排除 .env 等敏感文件）
git add -A

# 3. 确认 .env 没有被暂存（如果误加则取消）
git reset HEAD .env 2>/dev/null || true

# 4. 提交
git commit -m "$(cat <<'EOF'
refactor: 扁平化架构 + AI诊断/优化v3 + 清洗修复 + 文档同步

- 架构重构：移除旧 api/ 层，统一 routes/services/models 两层架构
- 诊断v3：ATS模拟器视角，5维度+优先级+关键词匹配+原文引用
- 优化v3：STAR法则+防编造规则+修复清单驱动+版本场景(A/B/C)
- 清洗修复：正则从白名单改为黑名单，保留邮箱/URL/特殊符号
- Bug修复：流式/非流式模板变量替换遗漏，前端jobDescription丢失
- 文档同步：API规范/诊断需求/设计文档/测试清单/上线检查清单全部更新

由 Claude Code 辅助开发
EOF
)"
```

### 2.4 推送到 GitHub

```bash
# 首次推送当前分支
git push -u origin refactor/flatten-architecture
```

### 2.5 合并到 main（可选）

```bash
# 本地切换到 main 并合并
git checkout main
git merge refactor/flatten-architecture
git push origin main
```

---

## 三、日常推送流程

```bash
# 1. 查看更改
git status

# 2. 暂存更改
git add <file1> <file2> ...
# 或添加所有：git add -A

# 3. 提交
git commit -m "描述信息"

# 4. 推送
git push
```

### 提交信息规范

| 前缀 | 用途 | 示例 |
|------|------|------|
| `feat:` | 新功能 | `feat: 添加简历导出PDF功能` |
| `fix:` | Bug 修复 | `fix: 修复流式输出模板变量未替换` |
| `refactor:` | 重构 | `refactor: 扁平化架构调整` |
| `docs:` | 文档 | `docs: 同步API接口规范文档` |
| `test:` | 测试 | `test: 新增模板变量替换验证用例` |
| `chore:` | 杂项 | `chore: 清理过时的skills文件` |

---

## 四、敏感文件保护

### .gitignore 必须包含

```gitignore
# 环境变量（含密钥）
.env

# Python
__pycache__/
*.pyc
*.pyo
.venv/
venv/

# IDE
.vscode/
.idea/

# 日志
logs/
*.log

# 证书
*.pem
*.key
*.crt
cert/

# 临时文件
*.tmp
*.bak
```

### 检查敏感文件是否被误提交

```bash
# 查看是否有 .env 在暂存区
git diff --cached --name-only | grep -i "\.env\|\.key\|\.pem"

# 查看历史中是否有敏感文件
git log --all --full-history -- .env
```

> ⚠️ 如果 `.env` 曾被提交过，需要清除历史记录或更换所有密钥！

---

## 五、常见问题

### Q: push 报 `Permission denied (publickey)`
```bash
# 确认 SSH key 已添加到 GitHub
ssh -T git@github.com

# 确认远程地址是 SSH 格式
git remote -v
# 应该是：git@github.com:lioning999/resume.git
```

### Q: push 报 `failed to push some refs`
```bash
# 远程有本地没有的提交，先拉取
git pull --rebase origin main
git push origin main
```

### Q: 分支合并冲突
```bash
# 查看冲突文件
git status

# 手动解决冲突后
git add <冲突文件>
git commit -m "merge: 解决合并冲突"
git push
```

### Q: 误提交了 .env
```bash
# 从 Git 跟踪中移除（保留本地文件）
git rm --cached .env
git commit -m "chore: 移除误提交的 .env"
git push

# 如果历史中有 .env，强烈建议更换所有密钥
```

---

## 六、仓库信息速查

| 项目 | 值 |
|------|-----|
| GitHub 用户名 | `lioning999` |
| 仓库名 | `resume` |
| SSH 地址 | `git@github.com:lioning999/resume.git` |
| HTTPS 地址 | `https://github.com/lioning999/resume.git` |
| SSH Key 路径 | `~/.ssh/id_ed25519` |
| 公钥路径 | `~/.ssh/id_ed25519.pub` |
| SSH Key 指纹 | `SHA256:74cBwvW105ey+17JCZ7VcEyUfevVXAhz1On13d3nU14` |
| Git Email | `lijinweidd@gmail.com` |
| Git User | `lioning999` |
