#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI简历API服务入口点
FastAPI应用主文件

启动命令:
    uvicorn main:app --reload --host 0.0.0.0 --port 8000

生产环境:
    gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8000
"""

import os
import sys
from pathlib import Path

# 添加项目根目录到Python路径，确保模块导入正确
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from api.database.connection import AsyncDatabaseConnection
from config import Config
import datetime

# 初始化配置
try:
    config = Config()
    config.validate()  # 验证必要配置
    print("配置验证通过")
except Exception as e:
    print(f"配置验证失败: {e}")
    sys.exit(1)

# 创建FastAPI应用实例
app = FastAPI(
    title="AI简历优化API",
    description="基于AI的简历智能诊断与优化服务，支持微信登录和支付",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json"
)

# 配置CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["*"],
    expose_headers=["*"],
    max_age=600,
)

# 数据库连接池生命周期管理
@app.on_event("startup")
async def startup_event():
    """应用启动时初始化数据库连接池"""
    try:
        await AsyncDatabaseConnection.get_pool()
        print("数据库连接池已建立")

        # 测试数据库连接
        conn = await AsyncDatabaseConnection.get_connection()
        try:
            await conn.ping(reconnect=True)
            print("数据库连接测试成功")
        finally:
            await AsyncDatabaseConnection.close_connection(conn)
    except Exception as e:
        print(f"数据库连接失败: {e}")
        # 生产环境可能需要更严格的错误处理
        if not config.TEST_MODE:
            raise

@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭时清理数据库连接池"""
    await AsyncDatabaseConnection.close_pool()
    print("数据库连接池已关闭")

# 健康检查端点
@app.get("/", tags=["健康检查"])
async def root():
    """根路径，返回服务状态"""
    return {
        "status": "running",
        "service": "AI简历优化API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health"
    }

@app.get("/health", tags=["健康检查"])
async def health_check():
    """健康检查端点，用于负载均衡和监控"""
    try:
        # 检查数据库连接
        conn = await AsyncDatabaseConnection.get_connection()
        try:
            await conn.ping(reconnect=False)
        finally:
            await AsyncDatabaseConnection.close_connection(conn)

        return {
            "status": "healthy",
            "database": "connected",
            "timestamp": datetime.datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"服务异常: {str(e)}"
        )

# 导入路由模块
# 注意：这里预留路由导入位置，后续添加具体路由模块
# from api.routers import auth, resume, payment

# 注册路由
# app.include_router(auth.router, prefix="/api/auth", tags=["认证"])
# app.include_router(resume.router, prefix="/api/resume", tags=["简历"])
# app.include_router(payment.router, prefix="/api/payment", tags=["支付"])

# 全局异常处理
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """全局异常处理"""
    return JSONResponse(
        status_code=500,
        content={
            "error": "internal_server_error",
            "message": "服务器内部错误",
            "detail": str(exc) if config.TEST_MODE else None
        }
    )

# 开发环境专用端点
if config.TEST_MODE:
    @app.get("/debug/config", tags=["调试"])
    async def debug_config():
        """调试端点：查看当前配置（仅测试模式可用）"""
        # 安全过滤敏感信息
        safe_config = {
            k: v for k, v in config.__dict__.items()
            if not any(sensitive in k.lower() for sensitive in ["key", "secret", "password", "token"])
        }
        return safe_config

# 应用启动提示
if __name__ == "__main__":
    import uvicorn
    import datetime

    print(f"""
    ============================================
    AI简历API服务启动
    时间: {datetime.datetime.now()}
    环境: {'测试模式' if config.TEST_MODE else '生产模式'}
    地址: http://{config.SERVER_HOST}:{config.SERVER_PORT}
    文档: http://{config.SERVER_HOST}:{config.SERVER_PORT}/docs
    ============================================
    """)

    uvicorn.run(
        "main:app",
        host=config.SERVER_HOST,
        port=config.SERVER_PORT,
        reload=config.TEST_MODE,  # 测试模式启用热重载
        log_level=config.LOG_LEVEL.lower()
    )