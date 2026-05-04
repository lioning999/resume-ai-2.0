"""
日志工具模块

【文件作用】
- 配置和提供日志记录功能
- 实现敏感信息脱敏，防止信息泄露
- 提供结构化日志记录方法

【方法列表】
- get_logger(name): 获取日志记录器实例
- mask_openid(openid): 脱敏openid，防止敏感信息泄露到日志
- mask_token(token): 脱敏token，防止敏感信息泄露到日志
- log_with_context(logger, level, message, **context): 记录结构化日志，自动脱敏敏感字段

【调用示例】
```python
# 获取日志记录器
from utils.logger import get_logger, log_with_context

logger = get_logger(__name__)

# 记录普通日志
logger.info("USER_LOGIN_SUCCESS user_id=123")

# 记录带上下文的结构化日志
log_with_context(logger, 'info', 'WECHAT_LOGIN_SUCCESS', 
                openid="o1234567890abcdef", 
                code_prefix="wx1234")
```

【调用方】
- 所有需要记录日志的模块
- 认证服务
- 文件处理模块
- API路由

【核心功能】
- 日志配置和初始化
- 敏感信息脱敏
- 结构化日志记录
- 文件和控制台双重日志输出

【依赖项】
- logging: 标准日志库
- os: 操作系统接口
- config.Config: 用于读取配置信息

【配置项】
- LOG_LEVEL: 日志级别
- LOG_DIR: 日志文件目录
"""

import logging
import os
from logging.handlers import RotatingFileHandler
from config import Config

# 日志级别配置
LOG_LEVEL = Config.LOG_LEVEL

# 日志文件路径
LOG_DIR = Config.LOG_DIR
LOG_FILE = os.path.join(LOG_DIR, "app.log")

# 确保日志目录存在
os.makedirs(LOG_DIR, exist_ok=True)

# 配置日志格式
log_formatter = logging.Formatter(
    '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# 创建日志处理器
file_handler = RotatingFileHandler(
    LOG_FILE,
    maxBytes=10 * 1024 * 1024,  # 10MB
    backupCount=5
)
file_handler.setFormatter(log_formatter)
file_handler.setLevel(LOG_LEVEL)

# 创建控制台处理器
console_handler = logging.StreamHandler()
console_handler.setFormatter(log_formatter)
console_handler.setLevel(LOG_LEVEL)

# 创建日志记录器
def get_logger(name):
    """
    获取日志记录器
    
    【作用】
    - 获取或创建指定名称的日志记录器
    - 配置日志处理器，确保日志同时输出到文件和控制台
    - 避免重复添加处理器
    
    【参数】
    - name: str - 日志记录器名称
    
    【返回值】
    - logging.Logger: 日志记录器实例
    
    【异常】
    - 无
    """
    logger = logging.getLogger(name)
    logger.setLevel(LOG_LEVEL)
    
    # 避免重复添加处理器
    if not logger.handlers:
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
    
    return logger


def mask_openid(openid: str) -> str:
    """
    脱敏openid，防止敏感信息泄露到日志
    
    【作用】
    - 对openid进行脱敏处理，只保留前6个字符
    - 防止敏感信息泄露到日志中
    
    【参数】
    - openid: str - 微信OpenID
    
    【返回值】
    - str: 脱敏后的字符串
    
    【异常】
    - 无
    """
    if not openid or len(openid) <= 6:
        return "***"  # 过短的openid直接返回脱敏值
    return f"{openid[:6]}***"


def mask_token(token: str) -> str:
    """
    脱敏token，防止敏感信息泄露到日志
    
    【作用】
    - 对token进行脱敏处理，只保留前10个字符
    - 防止敏感信息泄露到日志中
    
    【参数】
    - token: str - JWT令牌
    
    【返回值】
    - str: 脱敏后的字符串
    
    【异常】
    - 无
    """
    if not token or len(token) <= 10:
        return "***"
    return f"{token[:10]}***"


def log_with_context(logger, level: str, message: str, **context):
    """
    记录结构化日志，自动脱敏敏感字段，支持额外上下文信息
    
    【作用】
    - 记录结构化日志，支持额外上下文信息
    - 自动脱敏敏感字段，如openid、token、密码等
    - 支持不同级别的日志记录
    
    【参数】
    - logger: logging.Logger - 日志记录器实例
    - level: str - 日志级别（'info', 'warning', 'error', 'debug'）
    - message: str - 日志消息
    - **context: 额外上下文字段，自动脱敏敏感字段
    
    【返回值】
    - 无
    
    【异常】
    - 无
    """
    # 脱敏敏感字段
    safe_context = {}
    for key, value in context.items():
        if key == 'openid' and isinstance(value, str):
            safe_context[key] = mask_openid(value)
        elif key.endswith('_openid') and isinstance(value, str):
            safe_context[key] = mask_openid(value)
        elif key == 'token' and isinstance(value, str):
            safe_context[key] = mask_token(value)
        elif key.endswith('_token') and isinstance(value, str):
            safe_context[key] = mask_token(value)
        elif key in ['password', 'secret', 'key'] and isinstance(value, str):
            safe_context[key] = "***"
        else:
            safe_context[key] = value
    
    # 构建结构化日志消息
    context_str = " ".join(f"{k}={v}" for k, v in safe_context.items())
    full_message = f"{message} {context_str}" if context_str else message
    
    # 记录日志
    if level == 'debug':
        logger.debug(full_message)
    elif level == 'info':
        logger.info(full_message)
    elif level == 'warning':
        logger.warning(full_message)
    elif level == 'error':
        logger.error(full_message)
    else:
        logger.info(full_message)
