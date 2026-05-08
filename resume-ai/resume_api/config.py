# -*- coding: utf-8 -*-
# resume_api/config.py

import os
from dotenv import load_dotenv

# 获取当前文件所在目录的绝对路径
current_dir = os.path.dirname(os.path.abspath(__file__))
# 构建.env文件的完整路径
env_path = os.path.join(current_dir, '.env')
# 加载.env文件
load_dotenv(env_path)


class Config:
    # ── 数据库 ──────────────────────────────
    DATABASE_HOST: str = os.getenv("DATABASE_HOST", "")
    DATABASE_PORT: int = int(os.getenv("DATABASE_PORT", "3306"))
    DATABASE_NAME: str = os.getenv("DATABASE_NAME", "")
    DATABASE_USER: str = os.getenv("DATABASE_USER", "")
    DATABASE_PASSWORD: str = os.getenv("DATABASE_PASSWORD", "")
    DATABASE_URL: str = f"mysql+aiomysql://{DATABASE_USER}:{DATABASE_PASSWORD}@{DATABASE_HOST}:{DATABASE_PORT}/{DATABASE_NAME}"

    # ── JWT ─────────────────────────────────
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "")
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))

    # ── 微信登录 ─────────────────────────────
    WECHAT_APPID: str = os.getenv("WECHAT_APPID", "")
    WECHAT_SECRET: str = os.getenv("WECHAT_SECRET", "")
    WECHAT_LOGIN_URL: str = os.getenv("WECHAT_LOGIN_URL", "https://api.weixin.qq.com/sns/oauth2/access_token")
    DOMAIN: str = os.getenv("DOMAIN", "")
    FRONTEND_INDEX_PATH: str = os.getenv("FRONTEND_INDEX_PATH", "/index.html")
    TEST_MODE: bool = os.getenv("TEST_MODE", "false").lower() == "true"

    # ── 微信支付 ─────────────────────────────
    WECHAT_PAY_APPID: str = os.getenv("WECHAT_PAY_APPID", "")
    WECHAT_PAY_MCH_ID: str = os.getenv("WECHAT_PAY_MCH_ID", "")
    WXPAY_APIV3_KEY: str = os.getenv("WXPAY_APIV3_KEY", "")
    WXPAY_CERT_SERIAL_NO: str = os.getenv("WXPAY_CERT_SERIAL_NO", "")
    WXPAY_PRIVATE_KEY_PATH: str = os.getenv("WXPAY_PRIVATE_KEY_PATH", "")
    WXPAY_PUBLIC_KEY_ID: str = os.getenv("WXPAY_PUBLIC_KEY_ID", "")
    WXPAY_PUBLIC_KEY_PATH: str = os.getenv("WXPAY_PUBLIC_KEY_PATH", "")
    WECHAT_PAY_NOTIFY_URL: str = os.getenv("WECHAT_PAY_NOTIFY_URL", "")

    # ── 通义千问 ─────────────────────────────
    DASHSCOPE_API_KEY: str = os.getenv("DASHSCOPE_API_KEY", "")
    DASHSCOPE_BASE_URL: str = os.getenv("DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
    QWEN_MODEL_NAME: str = os.getenv("QWEN_MODEL_NAME", "qwen-plus")
    QWEN_TEMPERATURE: float = float(os.getenv("QWEN_TEMPERATURE", "0.7"))
    QWEN_MAX_TOKENS: int = int(os.getenv("QWEN_MAX_TOKENS", "2048"))
    QWEN_TOP_P: float = float(os.getenv("QWEN_TOP_P", "0.9"))
    QWEN_REQUEST_TIMEOUT: float = float(os.getenv("QWEN_REQUEST_TIMEOUT", "60"))
    QWEN_REQUEST_TK_TIMEOUT: float = float(os.getenv("QWEN_REQUEST_TK_TIMEOUT", "120"))
    QWEN_REQUEST_TK_MAX_TOKENS: int = int(os.getenv("QWEN_REQUEST_TK_MAX_TOKENS", "4096"))
    QWEN_REASONING_EFFORT: str = os.getenv("QWEN_REASONING_EFFORT", "medium")
    QWEN_CONNECT_TIMEOUT: float = float(os.getenv("QWEN_CONNECT_TIMEOUT", "10"))
    QWEN_MAX_RETRIES: int = int(os.getenv("QWEN_MAX_RETRIES", "3"))

    # ── 业务配置 ─────────────────────────────
    FREE_DIAGNOSE_TIMES: int = int(os.getenv("FREE_DIAGNOSE_TIMES", "5"))
    RESUME_TEXT_MAX_LENGTH: int = int(os.getenv("RESUME_TEXT_MAX_LENGTH", "10000"))
    JOB_DESCRIPTION_MAX_LENGTH: int = int(os.getenv("JOB_DESCRIPTION_MAX_LENGTH", "1000"))
    ALLOWED_EXTENSIONS: list = os.getenv("ALLOWED_EXTENSIONS", "pdf,docx").split(",")
    MAX_FILE_SIZE: int = int(os.getenv("MAX_FILE_SIZE", "5242880"))  # 5MB

    # ── 向后兼容（现有 payment_service.py 读取这些字段）
    OPTIMIZE_PLAN_1_PRICE: int = int(os.getenv("OPTIMIZE_PLAN_1_PRICE", "1000"))
    OPTIMIZE_PLAN_1_TIMES: int = int(os.getenv("OPTIMIZE_PLAN_1_TIMES", "1"))
    OPTIMIZE_PLAN_2_PRICE: int = int(os.getenv("OPTIMIZE_PLAN_2_PRICE", "2000"))
    OPTIMIZE_PLAN_2_TIMES: int = int(os.getenv("OPTIMIZE_PLAN_2_TIMES", "4"))

    # ── 日志 ─────────────────────────────────
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_DIR: str = os.getenv("LOG_DIR", "./logs")

    # ── 管理员后台 ─────────────────────────────
    ADMIN_PASSWORD: str = os.getenv("ADMIN_PASSWORD", "")

    # ── CORS ─────────────────────────────────
    CORS_ORIGINS: list = os.getenv("CORS_ORIGINS", "*").split(",")

    # ── 服务器配置 ─────────────────────────────
    SERVER_HOST: str = os.getenv("SERVER_HOST", "0.0.0.0")
    SERVER_PORT: int = int(os.getenv("SERVER_PORT", "8000"))

    # ── 启动校验 ─────────────────────────────
    @classmethod
    def validate(cls):
        required = [
            "DATABASE_HOST", "DATABASE_NAME", "DATABASE_USER", "DATABASE_PASSWORD",
            "JWT_SECRET_KEY",
            "WECHAT_APPID", "WECHAT_SECRET", "DOMAIN",
            "WECHAT_PAY_APPID", "WECHAT_PAY_MCH_ID", "WXPAY_APIV3_KEY",
            "WXPAY_CERT_SERIAL_NO", "WXPAY_PRIVATE_KEY_PATH", "WXPAY_PUBLIC_KEY_ID", "WXPAY_PUBLIC_KEY_PATH",
            "WECHAT_PAY_NOTIFY_URL",
            "DASHSCOPE_API_KEY",
            "ADMIN_PASSWORD"
        ]
        for key in required:
            if not getattr(cls, key, None):
                raise ValueError(f"必须配置环境变量: {key}")