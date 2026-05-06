"""简历服务：上传 + 诊断 + 优化（编排层 + 优化器 + AI API）"""
# [services] 职责: 业务逻辑+DB操作+第三方API | 禁止: 直接处理HTTP请求参数

import os
import json
import time
import asyncio
import logging
from typing import Optional, List, Dict, Union, Generator, AsyncGenerator, Any, cast
from openai import OpenAI, AsyncOpenAI, APIError, APITimeoutError, RateLimitError
from dotenv import load_dotenv
from fastapi import HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from requests.exceptions import Timeout as RequestsTimeout

from utils import file_utils
from utils.logger import get_logger, mask_openid
from utils.json_parser import safe_parse_json
from config import Config
from database import AsyncDatabaseConnection

load_dotenv()

logger = get_logger(__name__)
ALLOWED_EXTENSIONS = Config.ALLOWED_EXTENSIONS
MAX_FILE_SIZE = Config.MAX_FILE_SIZE

# ── Prompt 加载（纯文本，非技术人员可编辑）──
_prompts_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'prompts')

def _load_prompt(name: str) -> str:
    with open(os.path.join(_prompts_dir, f'{name}.txt'), 'r', encoding='utf-8') as f:
        return f.read().strip()

DIAGNOSE_SYSTEM = _load_prompt('diagnose')
OPTIMIZE_SYSTEM = _load_prompt('optimize')
INTERVIEW_SYSTEM = _load_prompt('interview')

def build_optimize_user_prompt(resume_text: str, version: str,
                                job_description: str = "", fix_list: Optional[list] = None) -> str:
    parts = [f"原始简历：\n{resume_text}"]
    if job_description:
        parts.append(f"目标岗位：\n{job_description}")
    if fix_list:
        parts.append(f"修复清单：\n{json.dumps(fix_list, ensure_ascii=False, indent=2)}")
    parts.append(f"优化版本：{version}")
    parts.append("请直接输出优化后的简历文本，不要添加任何额外说明。")
    return "\n\n".join(parts)


# ═══════════════════════════════════════════════════════════════
# AI 配置
# ═══════════════════════════════════════════════════════════════

class AIConfig:
    @staticmethod
    def get_client_config():
        return {
            "api_key": Config.DASHSCOPE_API_KEY,
            "base_url": Config.DASHSCOPE_BASE_URL,
            "timeout": Config.QWEN_REQUEST_TIMEOUT,
            "max_retries": Config.QWEN_MAX_RETRIES,
        }

    @staticmethod
    def get_model_config():
        return {
            "model": Config.QWEN_MODEL_NAME,
            "temperature": Config.QWEN_TEMPERATURE,
            "max_tokens": Config.QWEN_MAX_TOKENS,
            "top_p": Config.QWEN_TOP_P,
        }

    @staticmethod
    def get_system_prompt():
        return OPTIMIZE_SYSTEM


# ═══════════════════════════════════════════════════════════════
# 简历优化器（同步 + 异步）
# ═══════════════════════════════════════════════════════════════

class ResumeOptimizer:
    def __init__(self):
        self.client = OpenAI(**AIConfig.get_client_config())
        model_config = AIConfig.get_model_config()
        self.model = model_config["model"]
        self.temperature = model_config["temperature"]
        self.max_tokens = model_config["max_tokens"]
        self.top_p = model_config["top_p"]
        self.system_prompt = AIConfig.get_system_prompt()

    def _build_messages(self, user_prompt: str, system_prompt: Optional[str] = None) -> List[Dict[str, str]]:
        actual_system_prompt = system_prompt if system_prompt is not None else self.system_prompt
        return [
            {"role": "system", "content": actual_system_prompt},
            {"role": "user", "content": user_prompt}
        ]

    def optimize(self, prompt: str, stream: bool = False, on_chunk: Optional[callable] = None,
                 system_prompt: Optional[str] = None) -> Union[str, Generator[str, None, None]]:
        actual_system_prompt = system_prompt if system_prompt is not None else self.system_prompt
        try:
            kwargs: dict[str, Any] = dict(
                model=self.model,
                messages=self._build_messages(prompt, actual_system_prompt),
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                top_p=self.top_p,
                stream=stream,
            )
            if stream:
                kwargs["stream_options"] = {"include_usage": True}
            response = self.client.chat.completions.create(**kwargs)
            if not stream:
                content = response.choices[0].message.content
                usage = response.usage
                logger.info(f"[非流式] Token: 输入={usage.prompt_tokens}, 输出={usage.completion_tokens}")
                return content
            else:
                def _stream_generator():
                    full_text = []
                    usage = None
                    for chunk in response:
                        if chunk.choices and chunk.choices[0].delta.content:
                            content = chunk.choices[0].delta.content
                            full_text.append(content)
                            if on_chunk:
                                on_chunk(content)
                            yield content
                        if hasattr(chunk, 'usage') and chunk.usage:
                            usage = {
                                "prompt_tokens": chunk.usage.prompt_tokens,
                                "completion_tokens": chunk.usage.completion_tokens,
                                "total_tokens": chunk.usage.total_tokens
                            }
                    if usage:
                        logger.info(f"[流式] Token: 输入={usage['prompt_tokens']}, 输出={usage['completion_tokens']}")
                return _stream_generator()
        except (APITimeoutError, APIError, RateLimitError) as e:
            logger.error(f"[API 错误] {type(e).__name__}: {str(e)}")
            raise


class AsyncResumeOptimizer:
    def __init__(self):
        self.client = AsyncOpenAI(**AIConfig.get_client_config())
        model_config = AIConfig.get_model_config()
        self.model = model_config["model"]
        self.temperature = model_config["temperature"]
        self.max_tokens = model_config["max_tokens"]
        self.top_p = model_config["top_p"]
        self.system_prompt = AIConfig.get_system_prompt()

    def _build_messages(self, user_prompt: str, system_prompt: Optional[str] = None) -> List[Dict[str, str]]:
        actual_system_prompt = system_prompt if system_prompt is not None else self.system_prompt
        return [
            {"role": "system", "content": actual_system_prompt},
            {"role": "user", "content": user_prompt}
        ]

    async def optimize(self, prompt: str, stream: bool = False, on_chunk: Optional[callable] = None,
                       system_prompt: Optional[str] = None,
                       enable_thinking: bool = False) -> Union[str, AsyncGenerator[str, None]]:
        actual_system_prompt = system_prompt if system_prompt is not None else self.system_prompt
        try:
            kwargs: dict[str, Any] = dict(
                model=self.model,
                messages=self._build_messages(prompt, actual_system_prompt),
                max_tokens=self.max_tokens,
                stream=stream,
            )
            if not enable_thinking:
                kwargs["temperature"] = self.temperature
                kwargs["top_p"] = self.top_p
                kwargs["extra_body"] = {"thinking": {"type": "disabled"}}
            if stream:
                kwargs["stream_options"] = {"include_usage": True}
            if enable_thinking:
                kwargs["max_tokens"] = Config.QWEN_REQUEST_TK_MAX_TOKENS
                kwargs["extra_body"] = {"thinking": {"type": "enabled", "effort": Config.QWEN_REASONING_EFFORT}}
                kwargs["timeout"] = Config.QWEN_REQUEST_TK_TIMEOUT
            response = await self.client.chat.completions.create(**kwargs)
            if not stream:
                content = response.choices[0].message.content
                usage = response.usage
                logger.info(f"[非流式] Token: 输入={usage.prompt_tokens}, 输出={usage.completion_tokens}")
                return content
            else:
                async def _stream_generator():
                    full_text = []
                    usage = None
                    async for chunk in response:
                        if chunk.choices and chunk.choices[0].delta.content:
                            content = chunk.choices[0].delta.content
                            full_text.append(content)
                            if on_chunk:
                                on_chunk(content)
                            yield content
                        if hasattr(chunk, 'usage') and chunk.usage:
                            usage = {
                                "prompt_tokens": chunk.usage.prompt_tokens,
                                "completion_tokens": chunk.usage.completion_tokens,
                                "total_tokens": chunk.usage.total_tokens
                            }
                    if usage:
                        logger.info(f"[流式] Token: 输入={usage['prompt_tokens']}, 输出={usage['completion_tokens']}")
                return _stream_generator()
        except (APITimeoutError, APIError, RateLimitError) as e:
            logger.error(f"[API 错误] {type(e).__name__}: {str(e)}")
            raise


# ═══════════════════════════════════════════════════════════════
# Qwen 服务
# ═══════════════════════════════════════════════════════════════

class QwenService:
    def __init__(self, config):
        client_config = AIConfig.get_client_config()
        model_config = AIConfig.get_model_config()

        if config:
            self.api_key = getattr(config, 'DASHSCOPE_API_KEY', client_config['api_key'])
            self.base_url = getattr(config, 'DASHSCOPE_BASE_URL', client_config['base_url'])
            self.model = getattr(config, 'QWEN_MODEL_NAME', model_config['model'])
            self.temperature = float(getattr(config, 'QWEN_TEMPERATURE', model_config['temperature']))
            self.max_tokens = int(getattr(config, 'QWEN_MAX_TOKENS', model_config['max_tokens']))
            self.RESUME_TEXT_MAX_LENGTH = getattr(config, 'RESUME_TEXT_MAX_LENGTH', Config.RESUME_TEXT_MAX_LENGTH)
            self.JOB_DESCRIPTION_MAX_LENGTH = getattr(config, 'JOB_DESCRIPTION_MAX_LENGTH', Config.JOB_DESCRIPTION_MAX_LENGTH)
        else:
            self.api_key = client_config['api_key']
            self.base_url = client_config['base_url']
            self.model = model_config['model']
            self.temperature = model_config['temperature']
            self.max_tokens = model_config['max_tokens']
            self.RESUME_TEXT_MAX_LENGTH = Config.RESUME_TEXT_MAX_LENGTH
            self.JOB_DESCRIPTION_MAX_LENGTH = Config.JOB_DESCRIPTION_MAX_LENGTH

        self.base_url = self.base_url.strip().strip('`')
        if not self.api_key:
            raise ValueError("DASHSCOPE_API_KEY 未配置")

        if config:
            self.request_timeout = float(getattr(config, 'QWEN_REQUEST_TIMEOUT', 30))
            self.connect_timeout = float(getattr(config, 'QWEN_CONNECT_TIMEOUT', 10))
        else:
            self.request_timeout = 30
            self.connect_timeout = 10

        self.client = OpenAI(api_key=self.api_key, base_url=self.base_url, timeout=self.request_timeout)
        self.async_optimizer = AsyncResumeOptimizer()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass

    async def diagnose_resume(self, job_description: str, resume_text: str) -> dict:
        if len(resume_text) > self.RESUME_TEXT_MAX_LENGTH:
            resume_text = resume_text[:self.RESUME_TEXT_MAX_LENGTH] + "\n...(truncated)"
        if len(job_description) > self.JOB_DESCRIPTION_MAX_LENGTH:
            job_description = job_description[:self.JOB_DESCRIPTION_MAX_LENGTH] + "\n...(truncated)"

        system_prompt = DIAGNOSE_SYSTEM.replace("{{job_description}}", job_description)
        system_prompt = system_prompt.replace("{{resume_text}}", resume_text)
        user_content = "请根据岗位描述对简历进行诊断并返回JSON结果。"

        try:
            logger.info(f"开始调用AI诊断服务，提示词长度: {len(system_prompt)}")
            raw_result = await self.async_optimizer.optimize(
                user_content, stream=False, enable_thinking=True, system_prompt=system_prompt
            )
            logger.info(f"AI诊断服务调用成功，返回结果长度: {len(raw_result) if isinstance(raw_result, str) else 0}")
        except Exception as e:
            logger.error(f"AI诊断服务调用失败: {type(e).__name__}: {str(e)}")
            return {
                "dimensions": [],
                "overall": {"score": 0, "suggestions": ["AI服务暂时不可用，请稍后重试"]},
                "summary": "AI服务暂时不可用，请稍后重试"
            }

        result: Any = safe_parse_json(raw_result, fallback={"error": "JSON解析失败"})
        required = ["dimensions", "overall", "summary"]
        for field in required:
            if field not in result:
                logger.error(f"Missing required field: {field}")
                result[field] = [] if field == "dimensions" else ""
        return result

    async def optimize_resume(self, resume_text: str, version: str, stream: bool = False,
                               job_description: str = "", fix_list: Optional[list] = None):
        if len(resume_text) > self.RESUME_TEXT_MAX_LENGTH:
            resume_text = resume_text[:self.RESUME_TEXT_MAX_LENGTH] + "\n...(truncated)"
        if job_description and len(job_description) > self.JOB_DESCRIPTION_MAX_LENGTH:
            job_description = job_description[:self.JOB_DESCRIPTION_MAX_LENGTH] + "\n...(truncated)"

        system_prompt = OPTIMIZE_SYSTEM.replace("{{job_description}}", job_description or "")
        system_prompt = system_prompt.replace("{{resume_text}}", resume_text)
        system_prompt = system_prompt.replace("{{fix_list}}", json.dumps(fix_list, ensure_ascii=False, indent=2) if fix_list else "无特定修复清单，进行通用优化")
        system_prompt = system_prompt.replace("{{version}}", version)
        user_prompt = build_optimize_user_prompt(resume_text, version, job_description, fix_list)
        return await self.async_optimizer.optimize(user_prompt, stream=stream, system_prompt=system_prompt)

    async def generate_interview_questions(self, job_description: str, resume_text: str):
        system_prompt = INTERVIEW_SYSTEM.replace("{{job_description}}", job_description)
        system_prompt = system_prompt.replace("{{resume_text}}", resume_text)
        user_content = "请根据简历和岗位描述生成6道个性化面试题，返回JSON格式。"

        logger.info(f"开始流式生成面试题，提示词长度: {len(system_prompt)}")
        return await self.async_optimizer.optimize(
            user_content, stream=True, enable_thinking=False, system_prompt=system_prompt
        )


# ═══════════════════════════════════════════════════════════════
# 简历服务（编排层）
# ═══════════════════════════════════════════════════════════════

class ResumeService:
    @staticmethod
    async def upload_resume(file: UploadFile) -> str:
        logger.info(f"上传简历文件，文件名: {file.filename}")
        if file.filename:
            ext = os.path.splitext(file.filename)[1].lower().lstrip('.')
            if ext not in ALLOWED_EXTENSIONS:
                raise HTTPException(status_code=400, detail="只允许上传PDF和Word文件")
        else:
            raise HTTPException(status_code=400, detail="文件名不能为空")

        contents = await file.read()
        file_size = len(contents)
        if file_size > MAX_FILE_SIZE:
            raise HTTPException(status_code=400, detail="文件大小不能超过5MB")

        try:
            cleaned_text = await file_utils.parse_resume(file, content=contents)
            logger.info(f"文件解析成功，文件名: {file.filename}")
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            logger.error(f"文件解析失败: {type(e).__name__}: {str(e)}")
            from utils.exceptions import handle_exception
            app_error = handle_exception(e)
            raise app_error.to_http_exception()

        return cleaned_text

    @staticmethod
    async def diagnose_resume(job_description: str, resume_text: str, openid: str) -> tuple:
        logger.info(f"诊断简历，职位描述长度: {len(job_description)}, 简历长度: {len(resume_text)}, openid: {mask_openid(openid)}")
        ResumeService._validate_resume_text(resume_text)
        ResumeService._validate_job_description(job_description)
        ResumeService._validate_openid(openid)

        conn = None
        cursor = None
        start_time = time.time()

        try:
            conn = await AsyncDatabaseConnection.get_connection()
            cursor = await conn.cursor()
            await cursor.execute('START TRANSACTION')

            await cursor.execute(
                "SELECT diagnose_remain, version FROM members WHERE openid = %s", (openid,)
            )
            row = await cursor.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="会员不存在")

            diagnose_remain, diagnose_version = row
            if diagnose_remain <= 0:
                raise HTTPException(status_code=400, detail="诊断次数不足")

            await conn.commit()
            await cursor.close()
            await AsyncDatabaseConnection.close_connection(conn)
            logger.info("预检查事务提交成功，释放数据库连接")

            async with QwenService(Config) as qwen_service:
                diagnose_result = await qwen_service.diagnose_resume(job_description, resume_text)
            logger.info("AI诊断成功")

            conn = await AsyncDatabaseConnection.get_connection()
            cursor = await conn.cursor()
            await cursor.execute('START TRANSACTION')

            new_diagnose_remain = await ResumeService._deduct_quota(
                openid=openid, field='diagnose_remain', conn=conn, cursor=cursor,
                current_remain=diagnose_remain, original_version=diagnose_version,
                verify_after_deduction=True
            )

            await conn.commit()
            logger.info(f"诊断事务提交成功，剩余次数: {new_diagnose_remain}")

            # 异步写快照（失败不影响诊断响应）
            try:
                await ResumeService._save_snapshot(openid, resume_text, job_description, diagnose_result)
            except Exception as snapshot_err:
                logger.warning(f"简历快照写入失败（不影响诊断流程）: {mask_openid(openid)} error={str(snapshot_err)}")

            return diagnose_result, new_diagnose_remain
        except HTTPException:
            if conn:
                try:
                    await conn.rollback()
                except Exception:
                    pass
            raise
        except Exception as e:
            if conn:
                try:
                    await conn.rollback()
                except Exception:
                    pass
            logger.error(f"AI诊断服务失败: {type(e).__name__}: {str(e)}")
            from utils.exceptions import handle_exception
            app_error = handle_exception(e)
            raise app_error.to_http_exception()
        finally:
            elapsed_time = time.time() - start_time
            logger.info(f"诊断简历方法总耗时: {elapsed_time:.2f}秒")
            if cursor:
                try:
                    await cursor.close()
                except Exception:
                    pass
            if conn:
                try:
                    await AsyncDatabaseConnection.close_connection(conn)
                except Exception:
                    pass

    @staticmethod
    async def generate_interview_questions(resume_text: str, job_description: str, openid: str):
        logger.info(f"生成面试题，简历长度: {len(resume_text)}, 职位描述长度: {len(job_description)}, openid: {mask_openid(openid)}")

        start_time = time.time()
        try:
            ResumeService._validate_resume_text(resume_text)
            ResumeService._validate_job_description(job_description)
            ResumeService._validate_openid(openid)

            async with QwenService(Config) as qwen_service:
                result = await qwen_service.generate_interview_questions(job_description, resume_text)

            return ResumeService._create_interview_stream_generator(result, start_time)
        except HTTPException:
            raise
        except Exception as e:
            elapsed = time.time() - start_time
            logger.error(f"AI面试题生成服务失败: {type(e).__name__}: {str(e)}, 耗时: {elapsed:.2f}秒")
            from utils.exceptions import handle_exception
            app_error = handle_exception(e)
            raise app_error.to_http_exception()

    @staticmethod
    async def _create_interview_stream_generator(chunk_generator, start_time):
        """SSE 流式生成器：逐题推送面试题"""
        import asyncio
        buffer = ""
        yielded_count = 0
        last_heartbeat = time.time()

        async for chunk in chunk_generator:
            current_time = time.time()
            if current_time - last_heartbeat > 30:
                yield "event: heartbeat\ndata: {}\n\n"
                last_heartbeat = current_time

            if isinstance(chunk, str):
                buffer += chunk

            # Try to extract complete question objects
            new_questions, buffer = ResumeService._extract_questions_from_buffer(buffer)
            for q in new_questions:
                yield f"event: question\ndata: {json.dumps(q, ensure_ascii=False)}\n\n"
                yielded_count += 1

        # Final parse: try to get remaining questions from full JSON
        if yielded_count < 6:
            parsed = safe_parse_json(buffer, fallback={"questions": []})
            remaining = parsed.get("questions", []) if isinstance(parsed, dict) else []
            for q in remaining[yielded_count:]:
                yield f"event: question\ndata: {json.dumps(q, ensure_ascii=False)}\n\n"
                yielded_count += 1

        elapsed = time.time() - start_time
        logger.info(f"面试题流式生成完成，耗时: {elapsed:.2f}秒，问题数: {yielded_count}")
        yield f"event: complete\ndata: {{\"total\":{yielded_count}}}\n\n"

    @staticmethod
    def _extract_questions_from_buffer(buffer: str):
        """从部分JSON流中提取完整的question对象"""
        results = []
        remaining = buffer

        while True:
            start = remaining.find('{"q":')
            if start == -1:
                break

            depth = 0
            end = -1
            for i in range(start, len(remaining)):
                if remaining[i] == '{':
                    depth += 1
                elif remaining[i] == '}':
                    depth -= 1
                    if depth == 0:
                        end = i + 1
                        break

            if end == -1:
                break  # incomplete object

            obj_str = remaining[start:end]
            try:
                obj = json.loads(obj_str)
                results.append(obj)
                remaining = remaining[end:]
            except json.JSONDecodeError:
                break  # wait for more data

        return results, remaining

    @staticmethod
    async def _deduct_quota(openid: str, field: str, conn, cursor, current_remain: int,
                            original_version: int, verify_after_deduction: bool = True) -> int:
        ALLOWED_FIELDS = {'diagnose_remain', 'optimize_remain'}
        if field not in ALLOWED_FIELDS:
            raise ValueError(f"非法字段名: {field}")

        logger.info(f"开始扣减{field}，当前剩余次数: {current_remain}")
        await cursor.execute(
            f"UPDATE members SET {field} = {field} - 1, version = version + 1 "
            f"WHERE openid = %s AND {field} > 0 AND version = %s",
            (openid, original_version)
        )

        affected_rows = cursor.rowcount
        if affected_rows == 0:
            await cursor.execute(f"SELECT {field}, version FROM members WHERE openid = %s", (openid,))
            check_row = await cursor.fetchone()
            if check_row:
                current_value, current_version = check_row
                if current_value <= 0:
                    raise HTTPException(status_code=400, detail=f"{field}次数不足")
                elif current_version != original_version:
                    raise HTTPException(status_code=409, detail="数据已被修改，请重试")
                else:
                    raise HTTPException(status_code=500, detail=f"{field}扣减失败")
            else:
                raise HTTPException(status_code=404, detail="会员不存在")

        new_remain = current_remain - 1
        if verify_after_deduction:
            await cursor.execute(f"SELECT {field} FROM members WHERE openid = %s", (openid,))
            verify_row = await cursor.fetchone()
            if verify_row:
                actual_remain = verify_row[0]
                if actual_remain != new_remain:
                    logger.error(f"{field}扣减验证失败: 预期={new_remain}, 实际={actual_remain}")

        return new_remain

    @staticmethod
    async def optimize_resume(resume_text: str, version: str, openid: str, stream: bool = False,
                               job_description: str = "", fix_list: Optional[list] = None):
        logger.info(f"优化简历，版本: {version}, 简历长度: {len(resume_text)}, openid: {openid}, stream: {stream}, "
                     f"has_jd: {bool(job_description)}, fix_count: {len(fix_list) if fix_list else 0}")
        start_time = time.time()

        conn = None
        cursor = None

        try:
            ResumeService._validate_resume_text(resume_text)
            ResumeService._validate_version(version)
            ResumeService._validate_openid(openid)

            conn = await AsyncDatabaseConnection.get_connection()
            cursor = await conn.cursor()
            await cursor.execute('START TRANSACTION')

            await cursor.execute(
                "SELECT optimize_remain, updated_at, version FROM members WHERE openid = %s", (openid,)
            )
            row = await cursor.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="会员不存在")

            optimize_remain, optimize_updated_at, current_version = row
            if optimize_remain <= 0:
                await cursor.execute(
                    "SELECT out_trade_no, times FROM orders WHERE openid = %s AND status = 'pending' "
                    "AND created_at > DATE_SUB(NOW(), INTERVAL 10 MINUTE) ORDER BY created_at DESC LIMIT 1",
                    (openid,)
                )
                pending_order = await cursor.fetchone()
                if pending_order:
                    raise HTTPException(status_code=400, detail="支付处理中，请稍后再试")
                else:
                    raise HTTPException(status_code=400, detail="优化次数不足")

            await conn.commit()
            logger.info("优化预检查事务提交成功，释放数据库连接")

            if stream:
                return StreamingResponse(
                    ResumeService._create_stream_generator(
                        resume_text, version, openid, optimize_remain, optimize_updated_at, current_version,
                        job_description=job_description, fix_list=fix_list
                    ),
                    media_type="text/event-stream",
                    headers={
                        "Cache-Control": "no-cache, no-store, must-revalidate",
                        "Pragma": "no-cache", "Expires": "0", "Connection": "keep-alive"
                    }
                )
            else:
                return await ResumeService._sync_optimization(
                    resume_text, version, openid, optimize_remain, optimize_updated_at, current_version,
                    job_description=job_description, fix_list=fix_list
                )
        except (RequestsTimeout, asyncio.TimeoutError) as e:
            if conn:
                try:
                    await conn.rollback()
                except Exception:
                    pass
            elapsed_time = time.time() - start_time
            logger.error(f"AI优化服务超时: {type(e).__name__}: {str(e)}, 耗时: {elapsed_time:.2f}秒")
            raise HTTPException(status_code=504, detail="AI优化服务响应超时，请稍后重试")
        except HTTPException:
            if conn:
                try:
                    await conn.rollback()
                except Exception:
                    pass
            raise
        except Exception as e:
            if conn:
                try:
                    await conn.rollback()
                except Exception:
                    pass
            logger.error(f"AI优化服务失败: {type(e).__name__}: {str(e)}")
            from utils.exceptions import handle_exception
            app_error = handle_exception(e)
            raise app_error.to_http_exception()
        finally:
            if cursor:
                try:
                    await cursor.close()
                except Exception:
                    pass
            if conn:
                try:
                    await AsyncDatabaseConnection.close_connection(conn)
                except Exception:
                    pass

    @staticmethod
    async def _create_stream_generator(resume_text: str, version: str, openid: str,
                                       optimize_remain: int, optimize_updated_at: str, current_version: int,
                                       job_description: str = "", fix_list: Optional[list] = None):
        ai_service_connected = False
        first_chunk_yielded = False
        db_conn = None
        db_cursor = None

        try:
            logger.info("开始调用 Qwen 流式优化服务")
            async_optimizer = AsyncResumeOptimizer()
            system_prompt = OPTIMIZE_SYSTEM.replace("{{job_description}}", job_description or "")
            system_prompt = system_prompt.replace("{{resume_text}}", resume_text)
            system_prompt = system_prompt.replace("{{fix_list}}", json.dumps(fix_list, ensure_ascii=False, indent=2) if fix_list else "无特定修复清单，进行通用优化")
            system_prompt = system_prompt.replace("{{version}}", version)
            user_prompt = build_optimize_user_prompt(resume_text, version, job_description, fix_list)

            optimized_generator = await async_optimizer.optimize(
                prompt=user_prompt, stream=True, system_prompt=system_prompt
            )

            last_heartbeat_time = time.time()

            async for chunk in optimized_generator:
                current_time = time.time()
                if current_time - last_heartbeat_time > 30:
                    logger.info("发送流式心跳保持连接")
                    yield f"event: heartbeat\ndata: {{}}\n\n"
                    last_heartbeat_time = current_time

                if not ai_service_connected:
                    ai_service_connected = True
                    logger.info("AI 服务连接成功，开始扣减优化次数")
                    db_conn = await AsyncDatabaseConnection.get_connection()
                    db_cursor = await db_conn.cursor()
                    await db_cursor.execute('START TRANSACTION')

                    new_optimize_remain = await ResumeService._deduct_quota(
                        openid=openid, field='optimize_remain', conn=db_conn, cursor=db_cursor,
                        current_remain=optimize_remain, original_version=current_version,
                        verify_after_deduction=True
                    )
                    await db_conn.commit()
                    logger.info(f"流式优化扣减成功，剩余次数: {new_optimize_remain}")

                if isinstance(chunk, str):
                    chunk_data = {"event": "chunk", "optimized_text": chunk}
                    json_chunk = json.dumps(chunk_data, ensure_ascii=False)
                    yield f"data: {json_chunk}\n\n"
                else:
                    chunk_data = {"event": "chunk", "optimized_text": str(chunk)}
                    json_chunk = json.dumps(chunk_data, ensure_ascii=False)
                    yield f"data: {json_chunk}\n\n"

                first_chunk_yielded = True
                last_heartbeat_time = time.time()

            if not first_chunk_yielded:
                logger.error("AI 服务返回空内容")
                error_data = {"event": "error", "message": "AI优化服务返回空内容"}
                yield f"data: {json.dumps(error_data, ensure_ascii=False)}\n\n"
            else:
                logger.info("Qwen 流式优化服务完成")
                done_data = {"event": "done", "optimize_remain": new_optimize_remain}
                yield f"data: {json.dumps(done_data, ensure_ascii=False)}\n\n"

        except Exception as e:
            logger.error(f"AI流式优化服务失败: {type(e).__name__}: {str(e)}", exc_info=True)
            from utils.exceptions import handle_exception
            app_error = handle_exception(e)
            error_data = {"event": "error", "message": app_error.message, "code": app_error.code}
            yield f"data: {json.dumps(error_data, ensure_ascii=False)}\n\n"
        finally:
            if db_cursor is not None:
                try:
                    await db_cursor.close()
                except Exception as e:
                    logger.error(f"关闭游标失败: {str(e)}")
            if db_conn is not None:
                try:
                    await AsyncDatabaseConnection.close_connection(db_conn)
                except Exception as e:
                    logger.error(f"关闭数据库连接失败: {str(e)}")

    @staticmethod
    async def _sync_optimization(resume_text: str, version: str, openid: str,
                                 optimize_remain: int, optimize_updated_at: str, current_version: int,
                                 job_description: str = "", fix_list: Optional[list] = None):
        async_optimizer = AsyncResumeOptimizer()
        system_prompt = OPTIMIZE_SYSTEM.replace("{{job_description}}", job_description or "")
        system_prompt = system_prompt.replace("{{resume_text}}", resume_text)
        system_prompt = system_prompt.replace("{{fix_list}}", json.dumps(fix_list, ensure_ascii=False, indent=2) if fix_list else "无特定修复清单，进行通用优化")
        system_prompt = system_prompt.replace("{{version}}", version)
        user_prompt = build_optimize_user_prompt(resume_text, version, job_description, fix_list)

        optimization_result = await async_optimizer.optimize(
            prompt=user_prompt, stream=False, system_prompt=system_prompt
        )

        if isinstance(optimization_result, dict):
            result_dict = cast(dict[str, Any], optimization_result)
            if not result_dict.get("optimized_text"):
                if "content" in result_dict:
                    result_dict["optimized_text"] = result_dict["content"]
                else:
                    result_dict["optimized_text"] = str(result_dict)
            optimization_result = result_dict
        else:
            optimization_result = {"optimized_text": str(optimization_result)}

        optimized_text = optimization_result.get("optimized_text", "")
        logger.info("AI优化成功")

        conn = await AsyncDatabaseConnection.get_connection()
        cursor = await conn.cursor()
        try:
            await cursor.execute('START TRANSACTION')
            new_optimize_remain = await ResumeService._deduct_quota(
                openid=openid, field='optimize_remain', conn=conn, cursor=cursor,
                current_remain=optimize_remain, original_version=current_version,
                verify_after_deduction=True
            )
            await conn.commit()
            logger.info(f"优化事务提交成功，剩余次数: {new_optimize_remain}")
            return {"optimized_text": optimized_text, "optimize_remain": new_optimize_remain}
        except Exception:
            if conn:
                await conn.rollback()
            raise
        finally:
            if cursor:
                await cursor.close()
            if conn:
                await AsyncDatabaseConnection.close_connection(conn)

    # ── 验证方法 ──

    @staticmethod
    def _validate_resume_text(text: str) -> None:
        if not text or not text.strip():
            raise HTTPException(status_code=400, detail="简历文本不能为空")
        if len(text) > Config.RESUME_TEXT_MAX_LENGTH:
            raise HTTPException(status_code=400, detail=f"简历文本过长，最大{Config.RESUME_TEXT_MAX_LENGTH}字符")
        dangerous_patterns = ["<script", "javascript:", "onload=", "onerror="]
        for pattern in dangerous_patterns:
            if pattern in text.lower():
                raise HTTPException(status_code=400, detail="简历文本包含不安全内容")

    @staticmethod
    def _validate_job_description(text: str) -> None:
        if not text or not text.strip():
            raise HTTPException(status_code=400, detail="职位描述不能为空")
        if len(text) > Config.JOB_DESCRIPTION_MAX_LENGTH:
            raise HTTPException(status_code=400, detail=f"职位描述过长，最大{Config.JOB_DESCRIPTION_MAX_LENGTH}字符")

    @staticmethod
    def _validate_version(version: str) -> None:
        valid_versions = ["A", "B", "C", "a", "b", "c"]
        if version not in valid_versions:
            raise HTTPException(status_code=400, detail=f"无效的优化版本，支持的版本: A, B, C")

    @staticmethod
    def _validate_openid(openid: str) -> None:
        if not openid or not openid.strip():
            raise HTTPException(status_code=400, detail="用户标识不能为空")
        if len(openid) > 50:
            raise HTTPException(status_code=400, detail="用户标识格式错误")
        if len(openid) < 10:
            raise HTTPException(status_code=400, detail="用户标识格式错误")

    # ── 简历快照 + 用户反馈 ──

    @staticmethod
    async def _save_snapshot(openid: str, resume_text: str, job_description: str, diagnose_result: dict):
        """诊断后写入一条简历快照（每次诊断新增一条）"""
        conn = await AsyncDatabaseConnection.get_connection()
        cursor = await conn.cursor()
        try:
            await cursor.execute(
                "INSERT INTO resume_snapshots (openid, resume_text, job_description, diagnose_result) "
                "VALUES (%s, %s, %s, %s)",
                (openid, resume_text, job_description, json.dumps(diagnose_result, ensure_ascii=False))
            )
            await conn.commit()
            logger.info(f"简历快照写入成功: {mask_openid(openid)}")
        except Exception:
            await conn.rollback()
            raise
        finally:
            if cursor:
                await cursor.close()
            if conn:
                await AsyncDatabaseConnection.close_connection(conn)

    @staticmethod
    async def save_feedback(openid: str, feedback_type: str, rating: int, comment: Optional[str] = None):
        """保存用户反馈"""
        conn = await AsyncDatabaseConnection.get_connection()
        cursor = await conn.cursor()
        try:
            await cursor.execute(
                "INSERT INTO user_feedback (openid, feedback_type, rating, comment) VALUES (%s, %s, %s, %s)",
                (openid, feedback_type, rating, comment)
            )
            await conn.commit()
            logger.info(f"用户反馈保存成功: {mask_openid(openid)} type={feedback_type} rating={rating}")
        except Exception as e:
            await conn.rollback()
            raise
        finally:
            if cursor:
                await cursor.close()
            if conn:
                await AsyncDatabaseConnection.close_connection(conn)
