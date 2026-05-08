"""管理后台服务：密码验证 + snapshots/members CRUD"""
from datetime import datetime, timedelta, timezone
from typing import Any

import aiomysql
from jose import jwt
from config import Config
from database import AsyncDatabaseConnection
from utils.logger import get_logger, mask_openid

logger = get_logger(__name__)
ADMIN_TOKEN_EXPIRE_MINUTES = 720  # 12h


class AdminService:
    """管理后台业务逻辑"""

    # ── 认证 ──

    @staticmethod
    def verify_password(password: str) -> str | None:
        """验证密码，通过返回 admin JWT，失败返回 None"""
        if password != Config.ADMIN_PASSWORD:
            return None
        expire = datetime.now(timezone.utc) + timedelta(minutes=ADMIN_TOKEN_EXPIRE_MINUTES)
        payload: dict[str, Any] = {"sub": "admin", "role": "admin", "exp": expire}
        return jwt.encode(payload, Config.JWT_SECRET_KEY, algorithm=Config.JWT_ALGORITHM)

    @staticmethod
    def verify_token(token: str) -> bool:
        """验证 admin JWT，有效返回 True"""
        try:
            payload = jwt.decode(token, Config.JWT_SECRET_KEY, algorithms=[Config.JWT_ALGORITHM])
            return payload.get("role") == "admin"
        except Exception:
            return False

    # ── Snapshots CRUD ──

    @staticmethod
    async def list_snapshots(page: int, page_size: int, search: str = "") -> tuple[list[dict], int]:
        conn = None
        cursor = None
        try:
            conn = await AsyncDatabaseConnection.get_connection()
            cursor = await conn.cursor(aiomysql.DictCursor)

            if search:
                count_sql = "SELECT COUNT(*) as total FROM resume_snapshots WHERE openid LIKE %s"
                await cursor.execute(count_sql, (f"%{search}%",))
                total_row = await cursor.fetchone()
                total = total_row["total"] if total_row else 0

                offset = (page - 1) * page_size
                data_sql = (
                    "SELECT id, openid, CHAR_LENGTH(resume_text) as resume_text_len, "
                    "job_description, diagnose_result, created_at "
                    "FROM resume_snapshots WHERE openid LIKE %s "
                    "ORDER BY id DESC LIMIT %s OFFSET %s"
                )
                await cursor.execute(data_sql, (f"%{search}%", page_size, offset))
            else:
                count_sql = "SELECT COUNT(*) as total FROM resume_snapshots"
                await cursor.execute(count_sql)
                total_row = await cursor.fetchone()
                total = total_row["total"] if total_row else 0

                offset = (page - 1) * page_size
                data_sql = (
                    "SELECT id, openid, CHAR_LENGTH(resume_text) as resume_text_len, "
                    "job_description, diagnose_result, created_at "
                    "FROM resume_snapshots ORDER BY id DESC LIMIT %s OFFSET %s"
                )
                await cursor.execute(data_sql, (page_size, offset))

            items = await cursor.fetchall()
            for item in items:
                item["openid"] = mask_openid(item["openid"])
                diag = item.get("diagnose_result")
                if diag:
                    try:
                        import json
                        d = json.loads(diag) if isinstance(diag, str) else diag
                        item["diagnose_summary"] = d.get("overall", "无") if isinstance(d, dict) else "无"
                    except Exception:
                        item["diagnose_summary"] = "无"
                else:
                    item["diagnose_summary"] = "无"
                del item["diagnose_result"]
                if item.get("created_at") and hasattr(item["created_at"], "isoformat"):
                    item["created_at"] = item["created_at"].isoformat()

            return list(items), total
        finally:
            if cursor:
                await cursor.close()
            if conn:
                await AsyncDatabaseConnection.close_connection(conn)

    @staticmethod
    async def get_snapshot(snapshot_id: int) -> dict | None:
        conn = None
        cursor = None
        try:
            conn = await AsyncDatabaseConnection.get_connection()
            cursor = await conn.cursor(aiomysql.DictCursor)
            await cursor.execute(
                "SELECT id, openid, resume_text, job_description, diagnose_result, created_at "
                "FROM resume_snapshots WHERE id = %s",
                (snapshot_id,)
            )
            row = await cursor.fetchone()
            if not row:
                return None
            row["openid"] = mask_openid(row["openid"])
            if row.get("created_at") and hasattr(row["created_at"], "isoformat"):
                row["created_at"] = row["created_at"].isoformat()
            return dict(row)
        finally:
            if cursor:
                await cursor.close()
            if conn:
                await AsyncDatabaseConnection.close_connection(conn)

    @staticmethod
    async def batch_delete_snapshots(ids: list[int]) -> int:
        conn = None
        cursor = None
        try:
            conn = await AsyncDatabaseConnection.get_connection()
            cursor = await conn.cursor()
            placeholders = ",".join(["%s"] * len(ids))
            sql = f"DELETE FROM resume_snapshots WHERE id IN ({placeholders})"
            await cursor.execute(sql, tuple(ids))
            await conn.commit()
            return cursor.rowcount
        except Exception as e:
            if conn:
                await conn.rollback()
            raise e
        finally:
            if cursor:
                await cursor.close()
            if conn:
                await AsyncDatabaseConnection.close_connection(conn)

    # ── Members CRUD ──

    @staticmethod
    async def list_members(page: int, page_size: int, search: str = "") -> tuple[list[dict], int]:
        conn = None
        cursor = None
        try:
            conn = await AsyncDatabaseConnection.get_connection()
            cursor = await conn.cursor(aiomysql.DictCursor)

            if search:
                await cursor.execute(
                    "SELECT COUNT(*) as total FROM members WHERE openid LIKE %s",
                    (f"%{search}%",)
                )
                total_row = await cursor.fetchone()
                total = total_row["total"] if total_row else 0

                offset = (page - 1) * page_size
                await cursor.execute(
                    "SELECT openid, member_type, diagnose_remain, optimize_remain, created_at "
                    "FROM members WHERE openid LIKE %s ORDER BY created_at DESC LIMIT %s OFFSET %s",
                    (f"%{search}%", page_size, offset)
                )
            else:
                await cursor.execute("SELECT COUNT(*) as total FROM members")
                total_row = await cursor.fetchone()
                total = total_row["total"] if total_row else 0

                offset = (page - 1) * page_size
                await cursor.execute(
                    "SELECT openid, member_type, diagnose_remain, optimize_remain, created_at "
                    "FROM members ORDER BY created_at DESC LIMIT %s OFFSET %s",
                    (page_size, offset)
                )

            items = await cursor.fetchall()
            for item in items:
                item["member_type_cn"] = "付费会员" if item.get("member_type") == "paid" else "免费用户"
                if item.get("created_at") and hasattr(item["created_at"], "isoformat"):
                    item["created_at"] = item["created_at"].isoformat()

            return list(items), total
        finally:
            if cursor:
                await cursor.close()
            if conn:
                await AsyncDatabaseConnection.close_connection(conn)

    @staticmethod
    async def batch_delete_members(openids: list[str]) -> int:
        conn = None
        cursor = None
        try:
            conn = await AsyncDatabaseConnection.get_connection()
            cursor = await conn.cursor()
            placeholders = ",".join(["%s"] * len(openids))
            sql = f"DELETE FROM members WHERE openid IN ({placeholders})"
            await cursor.execute(sql, tuple(openids))
            await conn.commit()
            return cursor.rowcount
        except Exception as e:
            if conn:
                await conn.rollback()
            raise e
        finally:
            if cursor:
                await cursor.close()
            if conn:
                await AsyncDatabaseConnection.close_connection(conn)
