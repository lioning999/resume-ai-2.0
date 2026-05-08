"""管理后台路由：登录 + snapshots/members CRUD"""
from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.responses import JSONResponse
from models import AdminLoginRequest, BatchDeleteSnapshotsRequest, BatchDeleteMembersRequest
from services.admin import AdminService

router = APIRouter(prefix="/admin", tags=["admin"])


async def verify_admin_token(request: Request) -> str:
    """FastAPI 依赖：验证 admin JWT"""
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        raise HTTPException(status_code=401, detail="未提供认证令牌")
    try:
        scheme, token = auth_header.split(" ")
        if scheme.lower() != "bearer":
            raise HTTPException(status_code=401, detail="无效的认证头格式")
    except (ValueError, AttributeError):
        raise HTTPException(status_code=401, detail="无效的认证头格式")

    if not AdminService.verify_token(token):
        raise HTTPException(status_code=401, detail="认证令牌无效或已过期")

    return "admin"


# ── 认证 ──

@router.post("/login")
async def admin_login(req: AdminLoginRequest):
    token = AdminService.verify_password(req.password)
    if token is None:
        return JSONResponse(status_code=401, content={"code": 401, "data": None, "message": "密码错误"})
    return JSONResponse(content={"code": 200, "data": {"token": token}, "message": "登录成功"})


# ── Snapshots ──

@router.get("/snapshots")
async def list_snapshots(page: int = 1, page_size: int = 20, search: str = "", _admin: str = Depends(verify_admin_token)):
    items, total = await AdminService.list_snapshots(page, page_size, search)
    return JSONResponse(content={
        "code": 200,
        "data": {"items": items, "total": total, "page": page, "page_size": page_size},
        "message": "查询成功"
    })


@router.get("/snapshots/{snapshot_id}")
async def get_snapshot(snapshot_id: int, _admin: str = Depends(verify_admin_token)):
    detail = await AdminService.get_snapshot(snapshot_id)
    if detail is None:
        return JSONResponse(status_code=404, content={"code": 404, "data": None, "message": "快照不存在"})
    return JSONResponse(content={"code": 200, "data": detail, "message": "查询成功"})


@router.post("/snapshots/batch-delete")
async def batch_delete_snapshots(req: BatchDeleteSnapshotsRequest, _admin: str = Depends(verify_admin_token)):
    deleted_count = await AdminService.batch_delete_snapshots(req.ids)
    return JSONResponse(content={"code": 200, "data": {"deleted_count": deleted_count}, "message": "删除成功"})


# ── Members ──

@router.get("/members")
async def list_members(page: int = 1, page_size: int = 20, search: str = "", _admin: str = Depends(verify_admin_token)):
    items, total = await AdminService.list_members(page, page_size, search)
    return JSONResponse(content={
        "code": 200,
        "data": {"items": items, "total": total, "page": page, "page_size": page_size},
        "message": "查询成功"
    })


@router.post("/members/batch-delete")
async def batch_delete_members(req: BatchDeleteMembersRequest, _admin: str = Depends(verify_admin_token)):
    deleted_count = await AdminService.batch_delete_members(req.openids)
    return JSONResponse(content={"code": 200, "data": {"deleted_count": deleted_count}, "message": "删除成功"})
