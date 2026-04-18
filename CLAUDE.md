# AI简历项目 - Claude Code 配置

## 项目概述
这是一个AI简历应用项目，用于生成和管理个人简历，利用AI技术优化简历内容。

## 目录结构
```
ai-resume/                     # 项目根目录
├── .vscode/                   # (可选) VSCode 专用配置
├── resume-ai/                 # AI简历应用核心代码
│   ├── resume_api/            # Python后端API服务
│   │   ├── api/               # API模块
│   │   ├── cert/              # 证书目录
│   │   ├── config.py          # 配置文件
│   │   └── requirements.txt   # Python依赖
│   └── resume_web/            # 前端Web界面
│       ├── static/            # 静态资源
│       └── *.html             # HTML页面
├── docs/                      # 项目文档
├── tools/                     # 开发工具
├── claude_skills/             # Claude技能扩展
├── package.json               # Node.js项目配置（遗留）
├── CLAUDE.md                  # Claude Code 的核心配置文件
└── .gitignore                 # Git忽略文件
```

## 开发约定
- 后端Python代码放在 `resume-ai/resume_api/` 目录下
- 前端HTML/静态资源放在 `resume-ai/resume_web/` 目录下
- Python代码遵循PEP8规范，使用4空格缩进
- HTML/CSS/JavaScript代码保持简洁，遵循单一职责原则
- 重要函数和模块需要添加注释
- API接口文档在 `docs/` 目录中维护

## 构建与运行

### 后端API服务
```bash
# 进入后端目录
cd resume-ai/resume_api

# 安装Python依赖
pip install -r requirements.txt

# 开发模式运行（使用uvicorn）
# 请根据实际入口点调整模块路径，例如：uvicorn api.main:app
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# 生产模式运行（使用gunicorn）
gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8000
```

### 前端Web界面
前端为静态HTML文件，可直接在浏览器中打开或通过Web服务器部署：
```bash
# 使用Python简单HTTP服务器
cd resume-ai/resume_web
python -m http.server 8080
```

## 测试
目前暂无测试套件，计划将来添加Python测试框架（如pytest）进行单元测试。

## 代码风格

### Python代码
- 遵循PEP8规范
- 使用4空格缩进
- 字符串使用单引号（'）或双引号（"）保持一致
- 导入顺序：标准库、第三方库、本地模块
- 使用类型注解（Type Hints）

### HTML/CSS/JavaScript代码
- 使用2个空格缩进
- HTML属性使用双引号
- CSS选择器使用小写字母
- JavaScript使用ES6+语法，必要时使用分号

## 提交规范
- feat: 新功能
- fix: 修复bug
- docs: 文档更新
- style: 代码格式调整
- refactor: 代码重构
- test: 测试相关
- chore: 构建过程或辅助工具变动

## 注意事项
- 不要将敏感信息（如API密钥）提交到版本库
- 在 `.env` 文件中管理环境变量
- 定期更新依赖包版本