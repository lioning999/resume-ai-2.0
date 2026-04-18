# Skill使用指南 v1.0

## 🎯 概述

本文档介绍AI简历优化系统项目中的Skill使用方式，包括1个自研Skill和3个官方Skill。Skill是提高开发效率的工具，建议在日常开发中频繁使用。

## 📋 Skill总览

| 类型 | Skill名称 | 作用 | 使用频率 |
|------|-----------|------|---------|
| 🔧 **自研** | **`/api`** | API接口查询与验证 | 高（每天多次） |
| 👁️ **官方** | **`/review`** | 自动化代码审查 | 高（每次提交前） |
| 🔒 **官方** | **`/security-review`** | 专业安全审查 | 中（新功能完成时） |
| ✨ **官方** | **`/simplify`** | 代码简化与优化 | 中（发现复杂代码时） |

---

## 🔧 自研Skill：`/api`

### 功能描述
快速查询API接口详情、搜索接口、验证请求体格式、生成调用示例。

### 安装与配置
```bash
# 1. 确保Python 3.11+已安装
python --version

# 2. 安装依赖（如有）
# 当前版本无需额外依赖

# 3. 确保claude_skills/api_skill.py可执行
chmod +x claude_skills/api_skill.py
```

### 使用方式
**在Claude Code中调用**：
```
/api show /auth/wechat-login
/api search "微信登录"
/api validate '{"code": "wx_code"}'
/api example /resume/diagnose
```

**直接命令行调用**：
```bash
python claude_skills/api_skill.py show /auth/wechat-login
python claude_skills/api_skill.py search "支付"
python claude_skills/api_skill.py validate /auth/wechat-login '{"code": "test"}'
python claude_skills/api_skill.py example /pay/create-order
```

### 命令详解

#### 1. `show <endpoint>` - 显示接口详情
显示指定接口的完整信息，包括方法、路径、描述等。

**示例**：
```
/api show /auth/wechat-login
/api show /resume/diagnose
/api show /pay/create-order
```

**输出示例**：
```
📋 接口: POST /auth/wechat-login
📝 描述: 微信OAuth2登录，返回JWT

📖 详细内容请查看: docs/API接口规范.md
```

#### 2. `search <keyword>` - 搜索接口
根据关键词搜索相关接口。

**示例**：
```
/api search "微信登录"
/api search "支付"
/api search "简历"
```

**输出示例**：
```
🔍 搜索 '微信登录' 找到 2 个接口:

• POST /auth/wechat-login - 微信OAuth2登录，返回JWT
• GET /auth/callback/wechat - 微信登录回调（OAuth2网页授权）
```

#### 3. `validate <endpoint> <json>` - 验证请求体格式
验证JSON请求体格式是否正确。

**示例**：
```
/api validate /auth/wechat-login '{"code": "wx_code"}'
/api validate /resume/diagnose '{"job_description": "Java开发", "resume_text": "..."}'
```

**输出示例**：
```
✅ JSON格式验证通过

{
  "code": "wx_code"
}
```

#### 4. `example <endpoint>` - 生成调用示例
生成接口的调用示例（cURL格式）。

**示例**：
```
/api example /auth/wechat-login
/api example /resume/diagnose
/api example /pay/create-order
```

**输出示例**：
```
🔐 微信登录接口示例:

📥 请求:
```bash
curl -X POST "https://ai.zgnongda.cn/auth/wechat-login" \
  -H "Content-Type: application/json" \
  -d '{"code": "wx_code_from_wechat"}'
```

📤 成功响应:
```json
{
  "code": 200,
  "data": {
    "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "is_new_user": true,
    "diagnose_remain": 3,
    "optimize_remain": 0
  },
  "message": "登录成功"
}
```
```

### 数据源
Skill从 `docs/API接口规范.md` 读取数据，确保文档更新后Skill信息同步更新。

### 常见问题
1. **Skill无法调用**：检查Python环境，确保`claude_skills/api_skill.py`文件存在且可执行
2. **接口未找到**：检查接口路径是否正确，或使用`search`命令查找相似接口
3. **JSON验证失败**：检查JSON格式是否正确，确保使用单引号包裹JSON字符串

---

## 👁️ 官方Skill：`/review`

### 功能描述
自动化代码审查，检查代码质量、规范符合性、潜在问题。

### 使用场景
| 场景 | 使用方式 | 预期效果 |
|------|---------|---------|
| 提交代码前 | `/review` | 发现代码质量问题，提前修复 |
| 合并PR前 | `/review` | 确保代码质量达标 |
| 团队协作 | `/review` | 统一代码审查标准 |

### 使用方式
```
/review
```

### 检查内容
- 代码规范符合性（PEP 8等）
- 潜在bug和错误模式
- 性能问题
- 安全漏洞
- 代码复杂度

### 最佳实践
1. **频繁使用**：每次提交代码前都运行`/review`
2. **及时修复**：根据审查结果及时修复问题
3. **学习改进**：通过审查反馈提升编码水平

---

## 🔒 官方Skill：`/security-review`

### 功能描述
专业安全审查，检查安全漏洞、敏感信息泄露、权限问题等。

### 使用场景
| 场景 | 使用方式 | 预期效果 |
|------|---------|---------|
| 新功能完成时 | `/security-review` | 发现安全漏洞 |
| 发布前 | `/security-review` | 确保无安全风险 |
| 定期审计 | `/security-review` | 持续安全监控 |

### 使用方式
```
/security-review
```

### 检查内容
- SQL注入风险
- 敏感信息泄露
- 认证授权漏洞
- 输入验证缺失
- 文件上传安全

### 安全底线
以下问题必须修复：
- ❌ 硬编码密钥
- ❌ SQL字符串拼接
- ❌ 未经验证的用户输入
- ❌ 权限越界访问
- ❌ 敏感信息日志记录

---

## ✨ 官方Skill：`/simplify`

### 功能描述
代码简化与优化，识别复杂代码并提供简化建议。

### 使用场景
| 场景 | 使用方式 | 预期效果 |
|------|---------|---------|
| 发现复杂代码时 | `/simplify path/to/file.py` | 获得简化建议 |
| 重构前 | `/simplify` | 了解优化方向 |
| 性能优化时 | `/simplify` | 识别性能瓶颈 |

### 使用方式
```
/simplify
/simplify path/to/file.py
/simplify function_name
```

### 优化方向
- 函数拆分（超过50行）
- 复杂度降低
- 重复代码消除
- 设计模式应用
- 性能优化建议

### 宪法约束
- **函数长度**：任何函数超过50行即违宪，必须拆分
- **代码复杂度**：过高复杂度影响可维护性
- **重复代码**：DRY原则（Don't Repeat Yourself）

---

## 🔄 开发工作流集成

### 推荐工作流
```
1. 开始编码 → 随时使用 `/api` 查询接口
2. 完成函数 → 使用 `/simplify` 检查复杂度
3. 功能完成 → 使用 `/security-review` 安全检查
4. 提交前 → 使用 `/review` 代码审查
5. 部署前 → 对照部署清单检查
```

### 效率提升预期
| 任务 | 手动方式耗时 | 使用Skill后耗时 | 节省比例 |
|------|-------------|---------------|---------|
| 查询API接口 | 2-5分钟 | 10秒 | **95%** |
| 代码审查 | 30分钟/PR | 2分钟 | **93%** |
| 安全检查 | 2小时/迭代 | 10分钟 | **92%** |
| 代码优化 | 不定时发现 | 按需5分钟 | **50%+** |

**总计预估**：每周为团队节省 **8-10小时** 机械性工作时间。

---

## 📊 Skill使用统计

建议团队记录Skill使用情况，持续优化：

| Skill名称 | 日使用次数目标 | 实际使用 | 效果反馈 |
|-----------|---------------|---------|---------|
| `/api` | ≥5次/人/天 | | |
| `/review` | 每次提交前 | | |
| `/security-review` | 每周≥1次 | | |
| `/simplify` | 发现复杂代码时 | | |

---

## 🚀 下一步优化计划

### 短期优化（1-2周）
1. [ ] 增强`/api` Skill的文档解析能力
2. [ ] 添加接口请求体/响应体验证逻辑
3. [ ] 完善错误处理和用户引导

### 中期优化（1-2月）
1. [ ] 集成到git hooks（预提交检查）
2. [ ] 添加使用统计和反馈收集
3. [ ] 开发更多自研Skill（如`/db`、`/deploy`）

### 长期优化（3-6月）
1. [ ] 智能推荐系统（基于上下文推荐Skill）
2. [ ] 团队协作功能（Skill使用分享）
3. [ ] 与CI/CD深度集成

---

## 📝 反馈与改进

### 反馈渠道
1. **问题报告**：在项目issue中创建`[Skill]`标签的issue
2. **功能建议**：提出新的Skill需求或改进建议
3. **使用反馈**：分享Skill使用心得和效率提升数据

### 改进流程
```
发现问题 → 创建issue → 讨论方案 → 实施改进 → 验证效果
```

### 维护责任
| Skill类型 | 维护团队 | 更新频率 |
|-----------|---------|---------|
| 自研Skill | 开发团队 | 按需更新 |
| 官方Skill | Claude Code团队 | 自动更新 |

---

> **成功关键**：Skill的目的是解放开发者，让团队更专注于创造业务价值。养成使用Skill的习惯，将其融入日常开发工作流中。

**指南版本**：v1.0  
**最后更新**：2026-04-16  
**维护团队**：工具与效率团队  
**关联文档**：[工具栈方案设计.md](../.vscode/docs/工具栈方案设计.md)、[API接口规范.md](API接口规范.md)