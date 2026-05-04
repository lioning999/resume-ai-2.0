"""JWT 令牌生成与验证"""

from fastapi import Request
import os
from datetime import datetime, timedelta, timezone
from jose import jwt, JWTError
from dotenv import load_dotenv
from .logger import get_logger, mask_openid, mask_token
from config import Config

env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
load_dotenv(dotenv_path=env_path)

SECRET_KEY = Config.JWT_SECRET_KEY
ALGORITHM = Config.JWT_ALGORITHM

logger = get_logger(__name__)

logger.info(f"JWT_UTILS_INIT SECRET_KEY={SECRET_KEY[:10]}... ALGORITHM={ALGORITHM} SECRET_KEY_exists={SECRET_KEY is not None}")


def create_jwt(openid: str, expires_minutes: int = 1440) -> str:
    logger.info(f"JWT_CREATE_START openid={mask_openid(openid)} expires={expires_minutes}min")
    expire = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes)
    to_encode = {"sub": openid, "exp": expire}
    try:
        encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
        logger.info(f"JWT_CREATE_SUCCESS openid={mask_openid(openid)} token_length={len(encoded_jwt)}")
        return encoded_jwt
    except Exception as e:
        logger.error(f"JWT_CREATE_ERROR openid={mask_openid(openid)} error={str(e)}")
        raise


def verify_jwt(token: str) -> str:
    logger.info(f"JWT_VERIFY_START token_length={len(token)} token_prefix={mask_token(token)}")
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        openid = payload.get("sub") or payload.get("openid")
        if openid is None:
            logger.error("JWT_VERIFY_ERROR missing_sub_field")
            raise JWTError("无效的令牌：载荷中无用户标识")
        logger.info(f"JWT_VERIFY_SUCCESS openid={mask_openid(openid)}")
        return openid
    except JWTError as e:
        logger.error(f"JWT_VERIFY_ERROR error={str(e)} token_prefix={mask_token(token)}")
        raise JWTError(f"令牌验证失败：{str(e)}")
    except Exception as e:
        logger.error(f"JWT_VERIFY_UNKNOWN_ERROR error={str(e)} token_prefix={mask_token(token)}")
        raise


async def get_current_openid(request: Request) -> str:
    from fastapi import HTTPException
    try:
        auth_header = request.headers.get("Authorization")
        logger.info(f"GET_CURRENT_OPENID auth_header_exists={auth_header is not None}")
        if auth_header:
            logger.info(f"GET_CURRENT_OPENID header_value={auth_header[:50]}...")
        if not auth_header:
            logger.warning("请求头中未提供Authorization")
            raise HTTPException(status_code=401, detail="未提供认证令牌")
        if not auth_header.startswith("Bearer "):
            logger.warning("Authorization格式错误")
            raise HTTPException(status_code=401, detail="令牌格式错误")
        token = auth_header.split(" ")[1]
        if not token:
            logger.warning("令牌为空")
            raise HTTPException(status_code=401, detail="令牌为空")
        logger.info(f"GET_CURRENT_OPENID token_length={len(token)} token_prefix={token[:10]}...")
        openid = verify_jwt(token)
        if not openid:
            logger.warning("令牌中未包含openid")
            raise HTTPException(status_code=401, detail="令牌无效")
        return openid
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取当前openid失败: {e}")
        raise HTTPException(status_code=401, detail="认证失败")
