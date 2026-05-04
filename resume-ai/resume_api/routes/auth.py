"""认证路由：微信登录 + 回调 + Token交换 + 会员信息"""
# [routes] 职责: 参数校验(Pydantic)+调用service+返回{code,data,message} | 禁止: DB操作,业务逻辑,直接调AI

from fastapi import APIRouter, Depends, Query, HTTPException, Request
from fastapi.responses import RedirectResponse, JSONResponse
from models import (
    WechatLoginRequest, LoginResponse,
    TokenExchangeRequest, TokenExchangeResponse,
    MemberInfoResponse,
)
from services.auth import AuthService, MemberService, build_redirect_url
from config import Config
from utils.logger import get_logger
import urllib.parse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/wechat-login", response_model=LoginResponse)
async def wechat_login(req: WechatLoginRequest):
    result = await AuthService.wechat_login(req.code)
    return result


@router.get("/callback/wechat")
async def wechat_login_callback(code: str = Query(...), state: str = Query(...)):
    logger = get_logger(__name__)
    logger.info(f"[WECHAT_CALLBACK] 接收到微信回调 - code前缀: {code[:10] if code else 'None'}..., state: {state}")

    try:
        result = await AuthService.wechat_login(code)
        token = result["data"]["token"]
        auth_code = AuthService.generate_auth_code()
        store_success = await AuthService.store_auth_code(auth_code, token, ttl=300)
        if not store_success:
            logger.error("[SECURITY] 微信登录回调失败：无法存储认证code")
            return RedirectResponse(url=build_redirect_url({}, is_error=True))
        encoded_auth_code = urllib.parse.quote(auth_code)
        redirect_url = build_redirect_url({"auth_code": encoded_auth_code})
        logger.info(f"[SECURITY] 微信登录回调成功，生成安全code，code前缀: {auth_code[:8]}...")
        return RedirectResponse(url=redirect_url)
    except Exception as e:
        logger.error(f"[WECHAT_CALLBACK] 微信登录回调异常: {type(e).__name__}: {str(e)}")
        return RedirectResponse(url=build_redirect_url({}, is_error=True))


@router.post("/exchange", response_model=TokenExchangeResponse)
async def exchange_token(req: TokenExchangeRequest):
    logger = get_logger(__name__)
    if not req.code or len(req.code) < 10:
        logger.warning(f"[SECURITY] token交换失败：无效的code格式，code长度: {len(req.code) if req.code else 0}")
        raise HTTPException(status_code=400, detail="无效的认证code")

    try:
        decoded_code = urllib.parse.unquote(req.code)
        logger.debug(f"[SECURITY] 尝试交换认证code，code前缀: {decoded_code[:8]}...")
        token = await AuthService.exchange_auth_code(decoded_code)
        if token is None:
            logger.warning(f"[SECURITY] token交换失败：code无效或已过期，code前缀: {decoded_code[:8]}...")
            raise HTTPException(status_code=401, detail="认证code无效或已过期")
        logger.info(f"[SECURITY] token交换成功，code前缀: {decoded_code[:8]}...")
        return {"access_token": token, "token_type": "bearer"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[SECURITY] token交换异常: {type(e).__name__}: {str(e)}")
        raise HTTPException(status_code=500, detail="服务器内部错误")


@router.get("/info", response_model=MemberInfoResponse)
async def get_member_info(request: Request):
    openid = getattr(request.state, "openid", None)
    if not openid:
        raise HTTPException(status_code=401, detail="未认证")
    member_info = await MemberService.get_member_info(openid)
    return {"code": 200, "data": member_info, "message": "获取成功"}
