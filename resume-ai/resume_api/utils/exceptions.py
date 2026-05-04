"""
统一异常处理模块

【文件作用】
- 定义项目级的异常类，用于规范化错误处理和响应
- 提供异常转换功能，将底层异常转换为应用异常
- 确保错误处理的一致性和安全性

【方法列表】
- AppError(message, code, http_status, details): 应用基础异常类
- ValidationError(message, details): 输入验证错误
- AuthenticationError(message, details): 认证错误
- AuthorizationError(message, details): 授权错误
- ResourceNotFoundError(resource_type, resource_id, details): 资源未找到错误
- ServiceUnavailableError(service_name, details): 服务不可用错误
- ExternalServiceError(service_name, details): 外部服务错误
- DatabaseError(operation, details): 数据库错误
- OptimisticLockError(message, details): 乐观锁冲突异常
- InsufficientQuotaError(resource_type, details): 次数不足异常
- handle_exception(original_exception): 异常转换函数

【调用示例】
```python
# 抛出异常
from utils.exceptions import AuthenticationError
raise AuthenticationError(message="认证失败")

# 处理异常
from utils.exceptions import handle_exception
try:
    # 业务逻辑
except Exception as e:
    app_error = handle_exception(e)
    raise app_error.to_http_exception()
```

【调用方】
- 认证服务：处理认证相关错误
- 业务服务：处理业务逻辑错误
- API路由：处理请求验证错误
- 其他需要异常处理的模块

【核心功能】
- 统一异常处理
- 错误信息规范化
- 异常转换
- HTTP异常转换

【依赖项】
- fastapi.HTTPException：用于返回HTTP异常
- utils.logger：用于日志记录
"""

from typing import Optional, Dict, Any
from fastapi import HTTPException, status
from .logger import get_logger

logger = get_logger(__name__)


class AppError(Exception):
    """
    应用基础异常类
    所有业务异常都应继承此类，确保错误处理的一致性
    
    【作用】
    - 提供统一的异常基类
    - 标准化错误响应格式
    - 支持错误详情和HTTP状态码
    
    【参数】
    - message: str - 用户友好的错误信息
    - code: str - 错误代码（大写蛇形命名，如：INVALID_TOKEN, SERVICE_UNAVAILABLE）
    - http_status: int - HTTP状态码
    - details: Optional[Dict[str, Any]] - 额外的错误详情，用于调试
    
    【返回值】
    - 无
    
    【异常】
    - 无
    """
    
    def __init__(
        self,
        message: str,
        code: str = "INTERNAL_ERROR",
        http_status: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        details: Optional[Dict[str, Any]] = None
    ):
        """
        初始化应用异常
        
        【作用】
        - 初始化异常对象
        - 记录异常创建日志
        
        【参数】
        - message: str - 用户友好的错误信息
        - code: str - 错误代码（默认：INTERNAL_ERROR）
        - http_status: int - HTTP状态码（默认：500）
        - details: Optional[Dict[str, Any]] - 额外的错误详情（默认：{}）
        
        【返回值】
        - 无
        
        【异常】
        - 无
        """
        self.message = message
        self.code = code
        self.http_status = http_status
        self.details = details or {}
        super().__init__(self.message)
        logger.info(f"APP_ERROR_CREATED code={code} message={message}")
    
    def to_dict(self) -> Dict[str, Any]:
        """
        转换为字典格式，用于API响应
        
        【作用】
        - 将异常转换为标准的API响应格式
        - 确保响应包含code、data、message三要素
        
        【参数】
        - 无
        
        【返回值】
        - Dict[str, Any]: 错误响应字典
        
        【异常】
        - 无
        """
        return {
            "code": self.http_status,
            "data": None,
            "message": self.message
        }
    
    def to_http_exception(self) -> HTTPException:
        """
        转换为FastAPI HTTP异常
        
        【作用】
        - 将应用异常转换为FastAPI HTTP异常
        - 确保错误响应符合FastAPI规范
        
        【参数】
        - 无
        
        【返回值】
        - HTTPException: FastAPI HTTP异常对象
        
        【异常】
        - 无
        """
        return HTTPException(
            status_code=self.http_status,
            detail=self.to_dict()
        )


class ValidationError(AppError):
    """
    输入验证错误
    
    【作用】
    - 处理输入参数验证失败的情况
    - 返回400 Bad Request状态码
    
    【参数】
    - message: str - 错误信息（默认：输入验证失败）
    - details: Optional[Dict[str, Any]] - 额外的错误详情（默认：{}）
    
    【返回值】
    - 无
    
    【异常】
    - 无
    """
    
    def __init__(
        self,
        message: str = "输入验证失败",
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            message=message,
            code="VALIDATION_ERROR",
            http_status=status.HTTP_400_BAD_REQUEST,
            details=details
        )


class AuthenticationError(AppError):
    """
    认证错误
    
    【作用】
    - 处理认证失败的情况
    - 返回401 Unauthorized状态码
    
    【参数】
    - message: str - 错误信息（默认：认证失败）
    - details: Optional[Dict[str, Any]] - 额外的错误详情（默认：{}）
    
    【返回值】
    - 无
    
    【异常】
    - 无
    """
    
    def __init__(
        self,
        message: str = "认证失败",
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            message=message,
            code="AUTHENTICATION_ERROR",
            http_status=status.HTTP_401_UNAUTHORIZED,
            details=details
        )


class AuthorizationError(AppError):
    """
    授权错误
    
    【作用】
    - 处理权限不足的情况
    - 返回403 Forbidden状态码
    
    【参数】
    - message: str - 错误信息（默认：权限不足）
    - details: Optional[Dict[str, Any]] - 额外的错误详情（默认：{}）
    
    【返回值】
    - 无
    
    【异常】
    - 无
    """
    
    def __init__(
        self,
        message: str = "权限不足",
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            message=message,
            code="AUTHORIZATION_ERROR",
            http_status=status.HTTP_403_FORBIDDEN,
            details=details
        )


class ResourceNotFoundError(AppError):
    """
    资源未找到错误
    
    【作用】
    - 处理资源不存在的情况
    - 返回404 Not Found状态码
    
    【参数】
    - resource_type: str - 资源类型（默认：资源）
    - resource_id: Optional[str] - 资源ID（默认：None）
    - details: Optional[Dict[str, Any]] - 额外的错误详情（默认：{}）
    
    【返回值】
    - 无
    
    【异常】
    - 无
    """
    
    def __init__(
        self,
        resource_type: str = "资源",
        resource_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        message = f"{resource_type}不存在"
        if resource_id:
            message = f"{resource_type}[{resource_id}]不存在"
        
        super().__init__(
            message=message,
            code="RESOURCE_NOT_FOUND",
            http_status=status.HTTP_404_NOT_FOUND,
            details=details
        )


class ServiceUnavailableError(AppError):
    """
    服务不可用错误
    
    【作用】
    - 处理服务暂时不可用的情况
    - 返回503 Service Unavailable状态码
    
    【参数】
    - service_name: str - 服务名称（默认：服务）
    - details: Optional[Dict[str, Any]] - 额外的错误详情（默认：{}）
    
    【返回值】
    - 无
    
    【异常】
    - 无
    """
    
    def __init__(
        self,
        service_name: str = "服务",
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            message=f"{service_name}暂时不可用，请稍后重试",
            code="SERVICE_UNAVAILABLE",
            http_status=status.HTTP_503_SERVICE_UNAVAILABLE,
            details=details
        )


class ExternalServiceError(AppError):
    """
    外部服务错误
    
    【作用】
    - 处理外部服务调用失败的情况
    - 返回502 Bad Gateway状态码
    
    【参数】
    - service_name: str - 服务名称（默认：外部服务）
    - details: Optional[Dict[str, Any]] - 额外的错误详情（默认：{}）
    
    【返回值】
    - 无
    
    【异常】
    - 无
    """
    
    def __init__(
        self,
        service_name: str = "外部服务",
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            message=f"{service_name}调用失败",
            code="EXTERNAL_SERVICE_ERROR",
            http_status=status.HTTP_502_BAD_GATEWAY,
            details=details
        )


class DatabaseError(AppError):
    """
    数据库错误
    
    【作用】
    - 处理数据库操作失败的情况
    - 返回500 Internal Server Error状态码
    
    【参数】
    - operation: str - 操作名称（默认：数据库操作）
    - details: Optional[Dict[str, Any]] - 额外的错误详情（默认：{}）
    
    【返回值】
    - 无
    
    【异常】
    - 无
    """
    
    def __init__(
        self,
        operation: str = "数据库操作",
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            message=f"{operation}失败",
            code="DATABASE_ERROR",
            http_status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            details=details
        )


class OptimisticLockError(AppError):
    """
    乐观锁冲突异常
    
    【作用】
    - 处理数据库更新时的版本冲突
    - 返回409 Conflict状态码
    
    【条件或者场景】
    - 当乐观锁更新操作（UPDATE ... WHERE version=?）影响行数为0时抛出
    
    【禁止】
    - 不应在业务逻辑中捕获此异常后静默处理，应由重试装饰器统一处理
    
    【参数】
    - message: str - 错误信息（默认：操作冲突，请稍后重试）
    - details: Optional[Dict[str, Any]] - 额外的错误详情（默认：{}）
    
    【返回值】
    - 无
    
    【异常】
    - 无
    """
    
    def __init__(
        self,
        message: str = "操作冲突，请稍后重试",
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            message=message,
            code="OPTIMISTIC_LOCK_CONFLICT",
            http_status=status.HTTP_409_CONFLICT,
            details=details
        )


class InsufficientQuotaError(AppError):
    """
    次数不足异常
    
    【作用】
    - 处理用户剩余次数不足以执行操作的情况
    - 返回403 Forbidden状态码
    
    【条件或者场景】
    - 当diagnose_remain <= 0或optimize_remain <= 0时抛出
    
    【禁止】
    - 禁止在业务逻辑中返回通用错误代替此异常，应明确提示用户购买次数
    
    【参数】
    - resource_type: str - 资源类型（默认：次数）
    - details: Optional[Dict[str, Any]] - 额外的错误详情（默认：{}）
    
    【返回值】
    - 无
    
    【异常】
    - 无
    """
    
    def __init__(
        self,
        resource_type: str = "次数",
        details: Optional[Dict[str, Any]] = None
    ):
        message = f"{resource_type}不足，请购买后使用"
        super().__init__(
            message=message,
            code="INSUFFICIENT_QUOTA",
            http_status=status.HTTP_403_FORBIDDEN,
            details=details
        )


def handle_exception(original_exception: Exception) -> AppError:
    """
    异常转换函数
    
    【作用】
    - 将底层异常转换为适当的应用异常
    - 防止敏感信息泄露
    - 统一异常处理逻辑
    
    【参数】
    - original_exception: Exception - 原始异常
    
    【返回值】
    - AppError: 包装后的应用异常
    
    【异常】
    - 无
    """

    from aiohttp import ClientError
    from aiomysql import Error as MySQLError
    
    # 记录原始异常信息（用于内部日志）
    error_type = type(original_exception).__name__
    error_message = str(original_exception)
    
    logger.warning(f"EXCEPTION_HANDLED type={error_type} message={error_message[:100]}")
    
    if isinstance(original_exception, AppError):
        # 已经是应用异常，直接返回
        return original_exception
    
    elif isinstance(original_exception, ClientError):
        # HTTP客户端错误 -> 外部服务错误
        return ExternalServiceError(
            service_name="AI服务",
            details={"original_error": error_type}
        )
    
    elif isinstance(original_exception, MySQLError):
        # 数据库错误 -> 数据库错误
        return DatabaseError(
            operation="数据库查询",
            details={"original_error": error_type}
        )
    
    else:
        # 其他未知异常 -> 服务不可用
        return ServiceUnavailableError(
            service_name="系统服务",
            details={"original_error": error_type}
        )