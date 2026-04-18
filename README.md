# AI简历项目

一个利用AI技术优化简历内容的应用程序。

## 项目结构

```
your-project/          # 项目根目录
├── .vscode/           # (可选) VSCode 专用配置
├── src/               # 源代码目录
├── package.json       # 项目配置文件
├── CLAUDE.md          # Claude Code 的核心配置文件
└── .gitignore         # Git忽略文件
```

### 目录说明

- **.vscode/**: VSCode编辑器专用配置，如调试配置、扩展推荐等
- **src/**: 项目源代码目录，所有JavaScript/TypeScript源文件存放于此
- **package.json**: 项目配置文件，定义项目元数据、依赖和脚本命令
- **CLAUDE.md**: Claude Code的配置文件，包含项目约定和开发指南
- **.gitignore**: Git版本控制忽略文件列表

## 快速开始

### 安装依赖
```bash
npm install
```

### 运行项目
```bash
npm run dev
```

### 构建项目
```bash
npm run build
```

## 开发指南

1. 克隆项目到本地
2. 运行 `npm install` 安装依赖
3. 复制 `.env.example` 为 `.env` 并配置环境变量
4. 运行 `npm run dev` 启动开发服务器
5. 开始编码！

## 技术栈

- Node.js
- JavaScript/TypeScript
- 其他依赖见 package.json

## 许可证

MIT License