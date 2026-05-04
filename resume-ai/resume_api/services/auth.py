"""认证服务：微信OAuth2登录 + 会员信息查询 + URL构建"""
# [services] 职责: 业务逻辑+DB操作+第三方API | 禁止: 直接处理HTTP请求参数

import aiohttp
import json
import urllib.parse
import secrets
import time
import aiomysql
from typing import Any, Dict, Optional
from datetime import datetime
from database import AsyncDatabaseConnection
from utils.jwt import create_jwt
from fastapi import HTTPException
from utils.logger import get_logger, mask_openid
from config import Config
from utils.exceptions import handle_exception

logger = get_logger(__name__)


# ── URL 构建 ──

def build_redirect_url(params: Dict[str, str], is_error: bool = False) -> str:
    frontend_domain = Config.DOMAIN
    index_path = Config.FRONTEND_INDEX_PATH
    if is_error:
        query_string = "error=wechat_login_failed"
    else:
        query_string = urllib.parse.urlencode(params)
    redirect_url = f"{frontend_domain}{index_path}?{query_string}"
    logger.info(f"redirect_url = {redirect_url}")
    return redirect_url


# ── 认证服务 ──

class AuthService:
    _auth_code_cache: dict = {}

    @staticmethod
    async def wechat_login(code: str) -> dict:
        logger.info(f"WECHAT_LOGIN_START code_prefix={code[:10]}...")

        if Config.TEST_MODE and code.startswith("test_"):
            openid = f"mock_openid_{code[5:]}"
            logger.info(f"WECHAT_LOGIN_TEST_MODE code={code} openid={mask_openid(openid)}")
        elif code.startswith("test_"):
            logger.warning("SECURITY: 检测到测试代码尝试在生产环境登录")
            raise HTTPException(status_code=403, detail="测试功能在生产环境不可用")
        else:
            openid = await AuthService._call_wechat_api(code)

        try:
            is_new_user, diagnose_remain, optimize_remain = await AuthService._init_member(openid)
            token = create_jwt(openid)
            logger.info(f"WECHAT_LOGIN_COMPLETE openid={mask_openid(openid)}")
            return {
                "code": 200,
                "data": {
                    "token": token,
                    "is_new_user": is_new_user,
                    "diagnose_remain": diagnose_remain,
                    "optimize_remain": optimize_remain,
                },
                "message": "登录成功",
            }
        except aiohttp.ClientError as e:
            logger.error(f"WECHAT_API_ERROR error={str(e)}")
            raise HTTPException(status_code=500, detail="微信接口请求失败")
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"WECHAT_LOGIN_ERROR error={str(e)}")
            app_error = handle_exception(e)
            raise app_error.to_http_exception()

    @staticmethod
    async def _call_wechat_api(code: str) -> str:
        url = Config.WECHAT_LOGIN_URL
        params = {
            "appid": Config.WECHAT_APPID,
            "secret": Config.WECHAT_SECRET,
            "code": code,
            "grant_type": "authorization_code",
        }
        safe_params = params.copy()
        safe_params["secret"] = "***"
        logger.debug(f"WECHAT_API_REQUEST url={url}?{urllib.parse.urlencode(safe_params)}")

        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                content = await resp.read()
                try:
                    text_content = content.decode("utf-8")
                    data: Dict[str, Any] = json.loads(text_content)
                except json.JSONDecodeError:
                    text_content = content.decode("utf-8") if content else "无法解码"
                    raise HTTPException(status_code=400, detail=f"微信登录失败: 接口返回格式错误 - {text_content[:200]}")

                if "openid" not in data:
                    error_msg = data.get("errmsg", data.get("error_description", "未知错误"))
                    logger.error(f"WECHAT_LOGIN_ERROR error={error_msg}")
                    raise HTTPException(status_code=400, detail=f"微信登录失败: {error_msg}")

                openid = data["openid"]
                logger.info(f"WECHAT_LOGIN_SUCCESS openid={mask_openid(openid)}")
                return openid

    @staticmethod
    async def _init_member(openid: str) -> tuple:
        conn = None
        cursor = None
        try:
            conn = await AsyncDatabaseConnection.get_connection()
            cursor = await conn.cursor()
            free_diagnose = Config.FREE_DIAGNOSE_TIMES

            await cursor.execute("SELECT COUNT(*) FROM members WHERE openid = %s", (openid,))
            row = await cursor.fetchone()
            is_new_user = row[0] == 0

            await cursor.execute(
                """
                INSERT INTO members (openid, member_type, diagnose_remain, optimize_remain, version)
                VALUES (%s, 'free', %s, 0, 0)
                ON DUPLICATE KEY UPDATE openid = openid, version = version + 1
                """,
                (openid, free_diagnose),
            )
            await conn.commit()

            await cursor.execute(
                "SELECT diagnose_remain, optimize_remain FROM members WHERE openid = %s", (openid,)
            )
            member_info = await cursor.fetchone()
            diagnose_remain = member_info[0] if member_info else 0
            optimize_remain = member_info[1] if member_info else 0

            logger.info(f"MEMBER_DATA_PROCESSED openid={mask_openid(openid)} is_new={is_new_user}")
            return is_new_user, diagnose_remain, optimize_remain
        except Exception as e:
            if conn:
                try:
                    await conn.rollback()
                except Exception:
                    pass
            logger.error(f"DATABASE_ERROR error={str(e)}")
            return False, 0, 0
        finally:
            if cursor:
                await cursor.close()
            if conn:
                await AsyncDatabaseConnection.close_connection(conn)

    @staticmethod
    def generate_auth_code() -> str:
        return secrets.token_urlsafe(32)

    @staticmethod
    async def store_auth_code(auth_code: str, token: str, ttl: int) -> bool:
        try:
            expiry = time.time() + ttl
            AuthService._auth_code_cache[auth_code] = (token, expiry)
            return True
        except Exception as e:
            logger.error(f"[STORE_AUTH_CODE] 存储认证code失败: {str(e)}")
            return False

    @staticmethod
    async def exchange_auth_code(auth_code: str) -> Optional[str]:
        try:
            current_time = time.time()
            expired = [c for c, (_, exp) in AuthService._auth_code_cache.items() if exp < current_time]
            for c in expired:
                del AuthService._auth_code_cache[c]

            if auth_code not in AuthService._auth_code_cache:
                return None

            token, expiry = AuthService._auth_code_cache[auth_code]
            if expiry < current_time:
                del AuthService._auth_code_cache[auth_code]
                return None

            del AuthService._auth_code_cache[auth_code]
            return token
        except Exception:
            return None


# ── 会员服务 ──

class MemberService:
    @staticmethod
    async def get_member_info(openid: str) -> dict:
        logger.info(f"MEMBER_INFO_QUERY_START openid={mask_openid(openid)}")
        conn = None
        cursor = None
        try:
            conn = await AsyncDatabaseConnection.get_connection()
            cursor = await conn.cursor(aiomysql.DictCursor)
            await cursor.execute(
                "SELECT openid, member_type, diagnose_remain, optimize_remain, version, created_at, updated_at "
                "FROM members WHERE openid = %s",
                (openid,)
            )
            result = await cursor.fetchone()
            if result:
                logger.info(f"MEMBER_INFO_FOUND openid={mask_openid(openid)}")
                member_dict = dict(result)
                for key in ['created_at', 'updated_at']:
                    if key in member_dict and member_dict[key] is not None:
                        if isinstance(member_dict[key], datetime):
                            member_dict[key] = member_dict[key].isoformat()
                return member_dict
            else:
                logger.warning(f"MEMBER_NOT_FOUND openid={mask_openid(openid)}")
                raise HTTPException(status_code=404, detail="会员不存在")
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"MEMBER_INFO_QUERY_ERROR openid={mask_openid(openid)} error={str(e)}")
            raise
        finally:
            if cursor:
                await cursor.close()
            if conn:
                await AsyncDatabaseConnection.close_connection(conn)
