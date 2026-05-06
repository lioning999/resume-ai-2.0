"""MySQL 异步连接池 + 表结构初始化"""

import aiomysql
import pymysql
from config import Config
from utils.logger import get_logger

logger = get_logger(__name__)


class DatabaseConnection:
    """同步数据库连接（用于表初始化等一次性操作）"""

    _mysql_pool = None

    @staticmethod
    def get_connection():
        try:
            conn = pymysql.connect(
                host=Config.DATABASE_HOST,
                port=Config.DATABASE_PORT,
                user=Config.DATABASE_USER,
                password=Config.DATABASE_PASSWORD,
                database=Config.DATABASE_NAME,
                charset='utf8mb4',
                cursorclass=pymysql.cursors.DictCursor,
                autocommit=False
            )
            logger.info(f"DATABASE_CONNECTION_SUCCESS host={Config.DATABASE_HOST}")
            return conn
        except Exception as e:
            logger.error(f"DATABASE_CONNECTION_ERROR error={str(e)}")
            raise

    @staticmethod
    def close_connection(conn) -> None:
        if conn:
            try:
                conn.close()
                logger.info("DATABASE_CONNECTION_CLOSED")
            except Exception as e:
                logger.warning(f"DATABASE_CONNECTION_CLOSE_ERROR error={str(e)}")


class AsyncDatabaseConnection:
    """异步数据库连接池（FastAPI 使用）"""

    _pool = None

    @staticmethod
    async def get_pool():
        if AsyncDatabaseConnection._pool is None:
            try:
                AsyncDatabaseConnection._pool = await aiomysql.create_pool(
                    host=Config.DATABASE_HOST,
                    port=Config.DATABASE_PORT,
                    user=Config.DATABASE_USER,
                    password=Config.DATABASE_PASSWORD,
                    db=Config.DATABASE_NAME,
                    charset='utf8mb4',
                    minsize=5,
                    maxsize=20,
                    autocommit=True
                )
                logger.info(f"DATABASE_POOL_CREATED host={Config.DATABASE_HOST} port={Config.DATABASE_PORT} db={Config.DATABASE_NAME}")
            except Exception as e:
                logger.error(f"DATABASE_POOL_CREATE_ERROR error={str(e)}")
                raise
        return AsyncDatabaseConnection._pool

    @staticmethod
    async def get_connection():
        pool = await AsyncDatabaseConnection.get_pool()
        conn = await pool.acquire()
        logger.info("DATABASE_CONNECTION_ACQUIRED")
        return conn

    @staticmethod
    async def close_connection(conn):
        if AsyncDatabaseConnection._pool:
            try:
                AsyncDatabaseConnection._pool.release(conn)
                logger.info("DATABASE_CONNECTION_RELEASED")
            except Exception as e:
                logger.warning(f"DATABASE_CONNECTION_RELEASE_ERROR error={str(e)}")

    @staticmethod
    async def close_pool():
        if AsyncDatabaseConnection._pool:
            try:
                AsyncDatabaseConnection._pool.close()
                await AsyncDatabaseConnection._pool.wait_closed()
                AsyncDatabaseConnection._pool = None
                logger.info("DATABASE_POOL_CLOSED")
            except Exception as e:
                logger.error(f"DATABASE_POOL_CLOSE_ERROR error={str(e)}")
                raise


def init_mysql_tables():
    """创建 members、orders、resume_snapshots、user_feedback 表（如不存在）"""
    conn = DatabaseConnection.get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS members (
                openid VARCHAR(100) NOT NULL COMMENT '用户唯一标识',
                member_type VARCHAR(20) DEFAULT 'free' COMMENT '会员类型(free/paid)',
                diagnose_remain INT DEFAULT 5 COMMENT '诊断剩余次数',
                optimize_remain INT DEFAULT 0 COMMENT '优化剩余次数',
                version INT NOT NULL DEFAULT 0 COMMENT '乐观锁版本号',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
                PRIMARY KEY (openid),
                INDEX idx_members_openid (openid)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
        ''')
        logger.info("会员表创建成功")

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS orders (
                id INT AUTO_INCREMENT PRIMARY KEY COMMENT '自增主键',
                openid VARCHAR(100) NOT NULL COMMENT '用户唯一标识',
                out_trade_no VARCHAR(32) UNIQUE NOT NULL COMMENT '商户订单号(唯一)',
                transaction_id VARCHAR(64) NULL COMMENT '微信支付交易号',
                plan INT NOT NULL COMMENT '套餐类型',
                amount INT NOT NULL COMMENT '订单金额(分)',
                times INT NOT NULL COMMENT '购买次数',
                version INT NOT NULL DEFAULT 0 COMMENT '乐观锁版本号',
                status VARCHAR(20) DEFAULT 'pending' COMMENT '订单状态(pending/paid)',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '订单创建时间',
                paid_at TIMESTAMP NULL COMMENT '订单支付时间',
                INDEX idx_orders_openid (openid),
                INDEX idx_orders_status (status),
                INDEX idx_orders_out_trade_no (out_trade_no)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
        ''')
        logger.info("订单表创建成功")

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS resume_snapshots (
                id              INT AUTO_INCREMENT PRIMARY KEY COMMENT '自增主键',
                openid          VARCHAR(100)  NOT NULL COMMENT '用户唯一标识',
                resume_text     TEXT          NOT NULL COMMENT '清洗后的简历全文',
                job_description VARCHAR(500)  NULL     COMMENT '目标岗位描述',
                diagnose_result JSON          NULL     COMMENT 'AI诊断结果',
                created_at      TIMESTAMP     DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
                INDEX idx_snap_openid (openid)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
        ''')
        logger.info("简历快照表创建成功")
        # 迁移：UNIQUE → 普通 INDEX，允许每次诊断新增一条
        try:
            cursor.execute("ALTER TABLE resume_snapshots DROP INDEX idx_snap_openid")
            logger.info("快照表旧UNIQUE索引已删除")
        except Exception:
            pass
        try:
            cursor.execute("ALTER TABLE resume_snapshots ADD INDEX idx_snap_openid (openid)")
        except Exception:
            pass

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_feedback (
                id              INT AUTO_INCREMENT PRIMARY KEY COMMENT '自增主键',
                openid          VARCHAR(100)  NOT NULL COMMENT '用户唯一标识',
                feedback_type   ENUM('diagnose','optimize','interview') NOT NULL COMMENT '反馈场景',
                rating          TINYINT       NOT NULL COMMENT '1=满意, -1=不满意',
                comment         VARCHAR(500)  NULL     COMMENT '可选文字补充',
                created_at      TIMESTAMP     DEFAULT CURRENT_TIMESTAMP COMMENT '反馈时间',
                INDEX idx_fb_openid (openid),
                INDEX idx_fb_type (feedback_type),
                INDEX idx_fb_created (created_at)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
        ''')
        logger.info("用户反馈表创建成功")

        conn.commit()
        logger.info("MySQL 表初始化完成（4张表）")
    except Exception as e:
        conn.rollback()
        logger.error(f"MySQL 表初始化失败: {e}")
        raise
    finally:
        DatabaseConnection.close_connection(conn)
