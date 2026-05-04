"""
JSON解析工具模块

【文件作用】
- 提供安全的JSON解析功能
- 处理JSON解析异常
- 提供默认值支持

【方法列表】
- safe_parse_json(data, fallback=None): 安全解析JSON字符串

【调用示例】
```python
from utils.json_parser import safe_parse_json

result = safe_parse_json('{"key": "value"}', fallback={})
```

【调用方】
- Qwen服务：解析AI返回的JSON结果
- 其他需要JSON解析的模块

【核心功能】
- 安全JSON解析
- 异常处理
- 默认值支持

【依赖项】
- json: Python标准库
"""

import json
import logging

logger = logging.getLogger(__name__)


def safe_parse_json(data, fallback=None):
    """
    安全解析JSON字符串
    
    参数:
        data: 要解析的JSON字符串或数据
        fallback: 解析失败时的默认返回值
    
    返回:
        解析后的JSON对象或fallback值
    """
    if data is None:
        return fallback
    
    if isinstance(data, (dict, list)):
        return data
    
    if not isinstance(data, str):
        return fallback
    
    try:
        return json.loads(data)
    except json.JSONDecodeError as e:
        logger.warning(f"JSON解析失败: {e}, 数据: {data[:100]}")
        return fallback
    except Exception as e:
        logger.error(f"JSON解析异常: {e}")
        return fallback