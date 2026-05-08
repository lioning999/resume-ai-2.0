#!/usr/bin/env python3
"""种子数据批量诊断脚本 — 遍历文件夹中 PDF/DOCX 简历，调用 AI 诊断并写入 resume_snapshots。

用法:
    cd resume-ai/resume_api
    python scripts/seed_diagnose.py --folder D:\\resumes --jd "Java开发工程师..."

参数:
    --folder 必填  存放 PDF/DOCX 简历文件的目录路径
    --jd     必填  目标岗位描述，所有简历共用同一个 JD
    --openid 可选  写入 snapshots 时的 openid，默认 seed_admin
    --limit  可选  最多处理文件数，默认不限制（如 --limit 5 只处理前 5 个）

注意事项:
    - 脚本不扣除用户诊断次数，直接 INSERT 到 resume_snapshots 表
    - 单份简历 AI 诊断耗时 60-120 秒，10 份约 10-20 分钟
    - 单文件失败不会中断整个批次，失败的会在末尾汇总列出
    - 文本 < 100 字的简历会被跳过
    - 仅扫描 .pdf 和 .docx 文件，不支持 .doc 格式
    - 需要 .env 中配置好 DASHSCOPE_API_KEY 和数据库连接
    - Ctrl+C 可随时中断，已入库的快照不会回滚

示例:
    # 批量诊断 D 盘 resumes 目录下所有简历
    python scripts/seed_diagnose.py --folder D:\\resumes --jd "Java后端开发，Spring Boot，微服务..."

    # 指定 openid 方便后续在管理后台按 openid 搜索这批数据
    python scripts/seed_diagnose.py --folder D:\\resumes --jd "前端开发..." --openid seed_frontend

    # 先试 3 份看下效果
    python scripts/seed_diagnose.py --folder D:\\resumes --jd "测试岗位" --limit 3

    # 在管理后台看结果: 启动后端 + 管理前端，访问 http://localhost:8081/snapshots.html
    # 搜索 seed_admin 即可看到这批诊断结果
"""
import argparse
import asyncio
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import Config
from database import AsyncDatabaseConnection
from utils.file_utils import extract_text_from_pdf, extract_text_from_docx, clean_resume_text
from services.resume import QwenService
from utils.logger import get_logger

logger = get_logger(__name__)


def scan_folder(folder: str) -> list[Path]:
    """扫描目录，返回 pdf/docx 文件列表（按文件名排序）"""
    path = Path(folder)
    if not path.is_dir():
        print(f"错误: 目录不存在 — {folder}")
        sys.exit(1)

    files = []
    for ext in ('.pdf', '.docx'):
        for f in path.rglob(f'*{ext}'):
            if f.is_file():
                files.append(f)
    files.sort(key=lambda f: f.name.lower())
    return files


async def extract_text(filepath: Path) -> str:
    """读取文件并提取文本"""
    with open(filepath, 'rb') as fh:
        file_bytes = fh.read()

    ext = filepath.suffix.lower()
    if ext == '.pdf':
        raw = await extract_text_from_pdf(file_bytes)
    else:
        raw = await extract_text_from_docx(file_bytes)

    cleaned = await clean_resume_text(raw)
    return cleaned.strip()


async def diagnose_one(qwen: QwenService, resume_text: str, job_description: str) -> dict:
    """调用 AI 诊断单份简历"""
    return await qwen.diagnose_resume(job_description, resume_text)


async def save_snapshot(openid: str, resume_text: str, job_description: str, result: dict) -> bool:
    """写入 resume_snapshots 表"""
    conn = None
    cursor = None
    try:
        conn = await AsyncDatabaseConnection.get_connection()
        cursor = await conn.cursor()
        result_json = json.dumps(result, ensure_ascii=False)
        await cursor.execute(
            "INSERT INTO resume_snapshots (openid, resume_text, job_description, diagnose_result) "
            "VALUES (%s, %s, %s, %s)",
            (openid, resume_text, job_description, result_json)
        )
        await conn.commit()
        return True
    except Exception as e:
        if conn:
            try:
                await conn.rollback()
            except Exception:
                pass
        logger.error(f"保存快照失败: {e}")
        return False
    finally:
        if cursor:
            await cursor.close()
        if conn:
            await AsyncDatabaseConnection.close_connection(conn)


async def main():
    parser = argparse.ArgumentParser(description="种子数据批量诊断脚本")
    parser.add_argument("--folder", required=True, help="存放 PDF/DOCX 简历文件的目录路径")
    parser.add_argument("--jd", required=True, help="目标岗位描述（所有简历共用）")
    parser.add_argument("--openid", default="seed_admin", help="写入 snapshots 时的 openid（默认: seed_admin）")
    parser.add_argument("--limit", type=int, default=0, help="最多处理文件数（默认: 不限制）")
    args = parser.parse_args()

    files = scan_folder(args.folder)
    if args.limit > 0:
        files = files[:args.limit]

    print("=" * 60)
    print("种子数据批量诊断脚本")
    print("=" * 60)
    print(f"文件夹: {args.folder}")
    print(f"岗位描述: {args.jd[:80]}{'...' if len(args.jd) > 80 else ''}")
    print(f"文件数: {len(files)}")
    print(f"写入 openid: {args.openid}")
    print()

    if not files:
        print("未找到 PDF/DOCX 文件，退出。")
        return

    success = 0
    failed: list[tuple[str, str]] = []

    # 初始化 DB 连接池
    await AsyncDatabaseConnection.get_pool()

    async with QwenService(Config) as qwen:
        for i, fp in enumerate(files, 1):
            print(f"[{i}/{len(files)}] {fp.name} 开始处理...")
            start = time.time()

            try:
                # 提取文本
                text = await extract_text(fp)
                if len(text) < 100:
                    failed.append((fp.name, f"文本过短（仅 {len(text)} 字）"))
                    print(f"[{i}/{len(files)}] {fp.name} ✗ 跳过: 文本过短（{len(text)} 字）")
                    continue

                # AI 诊断
                result = await diagnose_one(qwen, text, args.jd)

                # 检查结果有效性
                if not result or not isinstance(result, dict):
                    failed.append((fp.name, "AI 返回格式异常"))
                    print(f"[{i}/{len(files)}] {fp.name} ✗ 失败: AI 返回格式异常")
                    continue

                # 入库
                saved = await save_snapshot(args.openid, text, args.jd, result)
                if not saved:
                    failed.append((fp.name, "数据库写入失败"))
                    print(f"[{i}/{len(files)}] {fp.name} ✗ 失败: 数据库写入失败")
                    continue

                elapsed = time.time() - start
                success += 1
                print(f"[{i}/{len(files)}] {fp.name} ✓ 诊断完成 (文本 {len(text)} 字, 耗时 {elapsed:.0f}s)")

            except KeyboardInterrupt:
                print(f"\n用户中断，已处理 {i - 1} 个文件")
                break
            except Exception as e:
                elapsed = time.time() - start
                failed.append((fp.name, str(e)))
                print(f"[{i}/{len(files)}] {fp.name} ✗ 失败: {e}")

    # 汇总
    print()
    print("=" * 60)
    print("完成汇总")
    print("=" * 60)
    print(f"总数: {len(files)} | 成功: {success} | 失败: {len(failed)}")
    if failed:
        print("失败文件:")
        for name, reason in failed:
            print(f"  - {name} → {reason}")
    print("=" * 60)

    # 清理
    await AsyncDatabaseConnection.close_pool()


if __name__ == "__main__":
    asyncio.run(main())
