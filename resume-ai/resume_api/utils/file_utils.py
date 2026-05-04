"""
文件处理工具模块

【文件作用】
- 解析上传的PDF或Word文件，提取文本并进行清洗
- 提供文件处理的异步操作，避免阻塞事件循环
- 实现文件解析结果的缓存，提高处理效率

【方法列表】
- get_file_hash(content): 计算文件内容的哈希值，用于缓存键
- cleanup_cache(): 清理缓存，当缓存大小超过限制时删除最旧的项
- extract_text_from_pdf(file_bytes): 从PDF二进制数据中提取文本
- extract_text_from_docx(file_bytes): 从Word(.docx)二进制数据中提取文本
- clean_resume_text(text): 清洗简历文本，去除多余空行、特殊字符，限制长度
- parse_resume(file, content=None): 主函数，根据上传的文件对象，解析并清洗文本

【调用示例】
```python
# 解析上传的文件
from utils.file_utils import parse_resume

async def process_upload(file):
    cleaned_text = await parse_resume(file)
    return cleaned_text
```

【调用方】
- 简历处理相关的API路由
- 简历分析服务
- 其他需要处理文件的模块

【核心功能】
- 文件文本提取
- 文本清洗和处理
- 文件解析结果缓存
- 异步文件处理

【依赖项】
- pdfplumber: 用于PDF文件文本提取
- python-docx: 用于Word文件文本提取
- asyncio: 提供异步操作支持
- concurrent.futures: 提供线程池支持
- hashlib: 用于计算文件哈希值
- re: 用于文本清洗
- io: 用于处理二进制数据
- config.Config: 用于读取配置信息
- utils.logger: 用于日志记录

【配置项】
- RESUME_TEXT_MAX_LENGTH: 简历文本最大长度限制
"""

import asyncio
import re
import io
import hashlib
import pdfplumber
from docx import Document
from concurrent.futures import ThreadPoolExecutor
from config import Config
from .logger import get_logger

logger = get_logger(__name__)

# 创建专用线程池，设置更大的线程池大小
FILE_PROCESSING_POOL = ThreadPoolExecutor(max_workers=8, thread_name_prefix="file_processing")

# 文件解析缓存（使用文件内容的哈希值作为键）
FILE_CACHE = {}
CACHE_SIZE_LIMIT = 100  # 缓存大小限制

# 计算文件内容的哈希值
def get_file_hash(content):
    """
    计算文件内容的哈希值，用于缓存键
    
    【作用】
    - 为文件内容生成唯一的哈希值，用于缓存键
    - 确保相同内容的文件只需要处理一次
    
    【参数】
    - content: bytes - 文件二进制内容
    
    【返回值】
    - str: 哈希值字符串
    
    【异常】
    - 无
    """
    return hashlib.md5(content).hexdigest()

# 清理缓存，保持缓存大小在限制内
def cleanup_cache():
    """
    清理缓存，当缓存大小超过限制时删除最旧的项
    
    【作用】
    - 保持缓存大小在合理范围内
    - 避免缓存占用过多内存
    
    【参数】
    - 无
    
    【返回值】
    - 无
    
    【异常】
    - 无
    """
    global FILE_CACHE
    if len(FILE_CACHE) > CACHE_SIZE_LIMIT:
        # 删除最旧的一半缓存项
        keys_to_remove = list(FILE_CACHE.keys())[:len(FILE_CACHE) // 2]
        for key in keys_to_remove:
            del FILE_CACHE[key]
        logger.info(f"FILE_CACHE_CLEANED removed={len(keys_to_remove)} remaining={len(FILE_CACHE)}")

async def extract_text_from_pdf(file_bytes):
    """
    从PDF二进制数据中提取文本
    
    【作用】
    - 从PDF文件中提取文本内容
    - 使用线程池执行同步操作，避免阻塞事件循环
    
    【参数】
    - file_bytes: bytes - 文件的二进制内容
    
    【返回值】
    - str: 提取的文本字符串
    
    【异常】
    - Exception: PDF解析失败时抛出
    """
    def sync_extract():
        text = ""
        try:
            logger.info(f"PDF_EXTRACT_START file_size={len(file_bytes)}")
            # 使用pdfplumber打开PDF文件，需要将二进制数据包装为BytesIO对象
            with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
                # 遍历每一页
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"  # 每页后加换行分隔
            logger.info(f"PDF_EXTRACT_SUCCESS pages={len(pdf.pages) if 'pdf' in locals() else 0}")
        except Exception as e:
            logger.error(f"PDF_EXTRACT_ERROR error={str(e)}")
            raise
        return text
    
    # 使用专用线程池执行同步操作
    return await asyncio.get_event_loop().run_in_executor(FILE_PROCESSING_POOL, sync_extract)

async def extract_text_from_docx(file_bytes):
    """
    从Word(.docx)二进制数据中提取文本
    
    【作用】
    - 从Word文件中提取文本内容
    - 使用线程池执行同步操作，避免阻塞事件循环
    
    【参数】
    - file_bytes: bytes - 文件的二进制内容
    
    【返回值】
    - str: 提取的文本字符串
    
    【异常】
    - Exception: Word文档解析失败时抛出
    """
    def sync_extract():
        text = ""
        try:
            # 使用python-docx打开文档，同样需要BytesIO
            doc = Document(io.BytesIO(file_bytes))
            # 提取所有段落的文本
            for para in doc.paragraphs:
                text += para.text + "\n"
            logger.info(f"DOCX_EXTRACT_SUCCESS paragraphs={len(doc.paragraphs)}")
        except Exception as e:
            logger.error(f"DOCX_EXTRACT_ERROR error={str(e)}")
            raise
        return text
    
    # 使用专用线程池执行同步操作
    return await asyncio.get_event_loop().run_in_executor(FILE_PROCESSING_POOL, sync_extract)

async def clean_resume_text(text):
    """
    清洗简历文本：去除多余空行、特殊字符，限制长度
    
    【作用】
    - 清洗简历文本，去除多余空行和特殊字符
    - 限制文本长度，确保符合AI输入要求
    
    【参数】
    - text: str - 原始文本
    
    【返回值】
    - str: 清洗后的文本
    
    【异常】
    - 无
    """
    # 1. 按行分割，去除每行首尾空格，过滤掉空行
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    # 2. 重新组合成文本，保留换行分隔
    cleaned = "\n".join(lines)
    
    # 3. 去除不可打印控制字符，保留所有可打印字符（含邮箱/URL/特殊符号）
    cleaned = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]', '', cleaned)
    
    # 4. 限制长度（AI输入限制，从配置读取）
    max_length = Config.RESUME_TEXT_MAX_LENGTH
    original_length = len(cleaned)
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length]
        logger.warning(f"TEXT_TRUNCATED original_length={original_length} truncated_to={max_length}")
    
    logger.info(f"TEXT_CLEANED original_length={original_length} cleaned_length={len(cleaned)}")
    return cleaned

async def parse_resume(file, content=None):
    """
    主函数：根据上传的文件对象，解析并清洗文本
    
    【作用】
    - 统一处理文件上传、解析和清洗流程
    - 实现文件解析结果的缓存，提高处理效率
    
    【参数】
    - file: UploadFile - FastAPI的UploadFile对象（来自请求）
    - content: bytes, optional - 文件的二进制内容，如果提供则直接使用，否则从file对象中读取
    
    【返回值】
    - str: 清洗后的文本字符串
    
    【异常】
    - ValueError: 不支持的文件格式
    - Exception: 文件处理失败时抛出
    """
    # 读取文件内容（二进制）
    if content is None:
        content = await file.read()
    
    file_size = len(content)
    logger.info(f"FILE_UPLOAD_START file_size={file_size} filename={file.filename}")
    
    # 计算文件哈希值，用于缓存
    file_hash = get_file_hash(content)
    
    # 检查缓存
    if file_hash in FILE_CACHE:
        logger.info(f"FILE_CACHE_HIT hash={file_hash[:10]}...")
        return FILE_CACHE[file_hash]
    
    # 获取文件名并提取扩展名
    filename = file.filename
    ext = filename.split('.')[-1].lower()
    
    try:
        if ext == 'pdf':
            text = await extract_text_from_pdf(content)
        elif ext == 'docx':
            text = await extract_text_from_docx(content)
        else:
            logger.error(f"UNSUPPORTED_FILE_TYPE ext={ext} filename={filename}")
            raise ValueError("不支持的文件格式，请上传PDF或Word文档（.docx）")
        
        # 清洗文本
        cleaned = await clean_resume_text(text)
        
        # 缓存结果
        FILE_CACHE[file_hash] = cleaned
        logger.info(f"FILE_CACHE_STORED hash={file_hash[:10]}... size={len(cleaned)}")
        
        # 清理缓存（如果需要）
        cleanup_cache()
        
        logger.info(f"FILE_PROCESSING_COMPLETE filename={filename} status=success")
        return cleaned
    except Exception as e:
        logger.error(f"FILE_PROCESSING_ERROR filename={filename} error={str(e)}")
        raise