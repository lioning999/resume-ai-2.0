"""JWT 认证中间件"""

from fastapi import Request
from fastapi.responses import JSONResponse
from utils.jwt import verify_jwt
from utils.logger import get_logger, mask_openid

EXCLUDE_PATHS = [
    "/auth/wechat-login",
    "/auth/callback/wechat",
    "/auth/exchange",
    "/pay/notify",
    "/docs",
    "/openapi.json",
    "/redoc",
    "/",
    "/health",
    "/static",
    "/admin"
]


async def jwt_auth_middleware(request: Request, call_next):
    logger = get_logger(__name__)

    if request.method == "OPTIONS":
        return await call_next(request)

    path = request.url.path
    if path == "/" or any(path.startswith(exclude_path) for exclude_path in EXCLUDE_PATHS if exclude_path != "/"):
        response = await call_next(request)
        return response

    auth_header = request.headers.get("Authorization")
    logger.info(f"JWT_AUTH_CHECK path={path} auth_header_exists={auth_header is not None}")
    if auth_header:
        logger.info(f"JWT_AUTH_CHECK header_value={auth_header[:50]}...")
    if not auth_header:
        logger.warning("JWT_AUTH_ERROR token=none")
        return JSONResponse(
            status_code=401,
            content={"code": 401, "data": None, "message": "未提供认证令牌"}
        )

    try:
        scheme, token = auth_header.split(" ")
        if scheme.lower() != "bearer":
            raise ValueError("Invalid authentication scheme")
    except (ValueError, AttributeError):
        logger.warning("JWT_AUTH_ERROR invalid_header")
        return JSONResponse(
            status_code=401,
            content={"code": 401, "data": None, "message": "无效的认证头格式"}
        )

    logger.info(f"JWT_AUTH_START token_length={len(token)} token_prefix={token[:10]}...")

    try:
        logger.info(f"JWT_AUTH_VERIFYING token={token}")
        openid = verify_jwt(token)
        logger.info(f"JWT_AUTH_SUCCESS openid={mask_openid(openid)}")
        request.state.openid = openid
        response = await call_next(request)
        return response
    except Exception as e:
        error_type = type(e).__name__
        logger.error(f"JWT_AUTH_ERROR error_type={error_type} error={str(e)} token_prefix={token[:10]}...")
        logger.error(f"JWT_AUTH_ERROR_FULL token={token}")
        import traceback
        logger.error(f"JWT_AUTH_TRACEBACK {traceback.format_exc()}")
        return JSONResponse(
            status_code=401,
            content={"code": 401, "data": None, "message": f"认证失败：{error_type}"}
        )
