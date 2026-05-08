"""Pydantic 请求/响应模型"""

from pydantic import BaseModel, Field, validator
from typing import Optional, Dict, Any
from datetime import datetime
from enum import Enum


class OrderCreateRequest(BaseModel):
    plan: int = Field(..., description="套餐类型：1: 基础套餐, 2: 高级套餐")


class WechatLoginRequest(BaseModel):
    code: str = Field(..., description="微信授权码")


class LoginResponse(BaseModel):
    code: int = Field(default=0, description="状态码")
    data: Dict[str, Any] = Field(..., description="响应数据，包含token等信息")
    message: str = Field(..., description="响应消息")


class DiagnoseRequest(BaseModel):
    resume_text: str = Field(..., description="简历文本")
    job_description: str = Field(..., description="职位描述")


class InterviewRequest(BaseModel):
    resume_text: str = Field(..., min_length=100, description="简历文本")
    job_description: str = Field(..., min_length=20, description="职位描述")


class FeedbackType(str, Enum):
    DIAGNOSE = "diagnose"
    OPTIMIZE = "optimize"
    INTERVIEW = "interview"


class FeedbackRequest(BaseModel):
    feedback_type: FeedbackType = Field(..., description="反馈场景：diagnose/optimize/interview")
    rating: int = Field(..., description="1=满意, -1=不满意")
    comment: Optional[str] = Field(default=None, max_length=500, description="可选文字补充")

    @validator('rating')
    def rating_must_be_1_or_minus1(cls, v):
        if v not in (1, -1):
            raise ValueError('rating 必须为 1 或 -1')
        return v


class OptimizeRequest(BaseModel):
    resume_text: str = Field(..., max_length=10000, description="简历文本")
    version: str = Field(..., description="优化版本，只接受A/B/C（大小写均可）")
    stream: bool = Field(default=False, description="是否流式输出")
    job_description: Optional[str] = Field(default=None, max_length=1000, description="岗位描述")
    fix_list: Optional[list] = Field(default=None, description="诊断修复清单 [{dimension,priority,issue,direction}]")


class WechatLoginResponse(BaseModel):
    code: int = Field(default=0, description="状态码")
    data: Dict[str, Any] = Field(..., description="响应数据")
    message: str = Field(..., description="响应消息")


class MemberInfoResponse(BaseModel):
    code: int = Field(default=200, description="状态码")
    data: dict = Field(..., description="会员信息数据")
    message: str = Field(default="获取成功", description="响应消息")


class OrderCreateResponse(BaseModel):
    code: int = Field(default=0, description="状态码")
    data: Dict[str, Any] = Field(..., description="响应数据")
    message: str = Field(..., description="响应消息")


class UploadResponse(BaseModel):
    code: int = Field(default=0, description="状态码")
    data: Dict[str, Any] = Field(..., description="响应数据")


class DiagnoseResponse(BaseModel):
    code: int = Field(default=0, description="状态码")
    data: Dict[str, Any] = Field(..., description="诊断结果数据")


class OptimizeResponse(BaseModel):
    code: int = Field(default=0, description="状态码")
    data: Dict[str, Any] = Field(..., description="优化结果数据")


class OrderStatusResponse(BaseModel):
    code: int = Field(default=200, description="状态码")
    data: Dict[str, Any] = Field(..., description="响应数据")
    message: str = Field(default="查询成功", description="响应消息")


class OrderStatus(str, Enum):
    PENDING = "pending"
    PAID = "paid"


class TokenExchangeRequest(BaseModel):
    code: str = Field(..., description="一次性认证code，通过微信回调获取")


class TokenExchangeResponse(BaseModel):
    access_token: str = Field(..., description="JWT访问令牌")
    token_type: str = Field(default="bearer", description="令牌类型")


class ErrorResponse(BaseModel):
    code: int = Field(..., description="错误码")
    message: str = Field(..., description="错误信息")


# ── 管理后台 ──

class AdminLoginRequest(BaseModel):
    password: str = Field(..., min_length=1, description="管理员密码")


class BatchDeleteSnapshotsRequest(BaseModel):
    ids: list[int] = Field(..., min_length=1, description="要删除的快照 ID 列表")


class BatchDeleteMembersRequest(BaseModel):
    openids: list[str] = Field(..., min_length=1, description="要删除的用户 openid 列表")
