"""简历路由：上传 + 诊断 + 优化"""
# [routes] 职责: 参数校验(Pydantic)+调用service+返回{code,data,message} | 禁止: DB操作,业务逻辑,直接调AI

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import JSONResponse, StreamingResponse
from models import UploadResponse, DiagnoseRequest, DiagnoseResponse, OptimizeRequest, OptimizeResponse, InterviewRequest, FeedbackRequest
from services.resume import ResumeService
from config import Config
from utils.logger import get_logger
from utils.jwt import get_current_openid
from fastapi import HTTPException

logger = get_logger(__name__)
router = APIRouter(prefix="/resume", tags=["resume"])


@router.post("/upload", response_model=UploadResponse)
async def upload_resume(file: UploadFile = File(...), openid: str = Depends(get_current_openid)):
    logger.info(f"UPLOAD_START openid={openid} filename={file.filename}")
    cleaned_text = await ResumeService.upload_resume(file)
    logger.info(f"UPLOAD_SUCCESS openid={openid} filename={file.filename} text_length={len(cleaned_text) if cleaned_text else 0}")
    return {"code": 0, "data": {"cleaned_text": cleaned_text}}


@router.post("/diagnose", response_model=DiagnoseResponse)
async def diagnose(req: DiagnoseRequest, openid: str = Depends(get_current_openid)):
    diagnose_result, new_remain = await ResumeService.diagnose_resume(req.job_description, req.resume_text, openid)
    logger.info(f"Qwen诊断返回结果: {str(diagnose_result)[:500]}...")
    return JSONResponse(
        content={"code": 200, "message": "诊断成功", "data": {"diagnose_result": diagnose_result, "diagnose_remain": new_remain}},
        headers={"Cache-Control": "no-cache, no-store, must-revalidate", "Pragma": "no-cache", "Expires": "0"}
    )


@router.post("/optimize", response_model=OptimizeResponse)
async def optimize(req: OptimizeRequest, openid: str = Depends(get_current_openid)):
    stream = req.stream if hasattr(req, 'stream') else False
    result = await ResumeService.optimize_resume(
        req.resume_text, req.version, openid, stream=stream,
        job_description=req.job_description or "", fix_list=req.fix_list
    )

    if isinstance(result, StreamingResponse):
        return result

    optimized_text = result.get('optimized_text', '')
    optimize_remain = result.get('optimize_remain')
    logger.info(f"Qwen优化返回结果: 优化文本长度={len(optimized_text)}, 剩余次数={optimize_remain}")
    return JSONResponse(
        content={"code": 200, "message": "优化成功", "data": result},
        headers={"Cache-Control": "no-cache, no-store, must-revalidate", "Pragma": "no-cache", "Expires": "0"}
    )


@router.post("/interview-questions")
async def interview_questions(req: InterviewRequest, openid: str = Depends(get_current_openid)):
    result = await ResumeService.generate_interview_questions(req.resume_text, req.job_description, openid)
    return StreamingResponse(
        result,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"}
    )


@router.post("/feedback")
async def submit_feedback(req: FeedbackRequest, openid: str = Depends(get_current_openid)):
    await ResumeService.save_feedback(openid, req.feedback_type.value, req.rating, req.comment)
    return JSONResponse({"code": 200, "data": None, "message": "感谢反馈"})
