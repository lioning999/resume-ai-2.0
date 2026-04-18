# -*- coding: utf-8 -*-
"""
AI 提示词模块包初始化文件

包的作用：
- 管理所有 AI 提示词模板
- 提供提示词的导入接口
- 维护提示词模板的目录结构

包内容列表：
- optimize 模块：简历优化提示词
- diagnose 模块：简历诊断提示词

使用示例：
```python
# 导入所有提示词模块
from api.prompts import optimize, diagnose

# 导入特定提示词
from api.prompts.optimize import OPTIMIZE_SYSTEM
from api.prompts.diagnose import DIAGNOSE_SYSTEM
```

使用方式：
- AI 对话：将提示词发送给 AI 对话
- 业务逻辑：根据场景选择不同的提示词

包的功能：
- 提示词模块导出
- 版本信息

包的要求：
- 无特殊要求

包的依赖：
- 无外部依赖
"""

from . import optimize
from . import diagnose

# 导出常量，方便直接导入
from .optimize import OPTIMIZE_SYSTEM
from .diagnose import DIAGNOSE_SYSTEM

__all__ = [
    "optimize",
    "diagnose",
    "OPTIMIZE_SYSTEM",
    "DIAGNOSE_SYSTEM"
]
