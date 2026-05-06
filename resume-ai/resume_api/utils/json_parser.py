""" JSON解析工具模块 """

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