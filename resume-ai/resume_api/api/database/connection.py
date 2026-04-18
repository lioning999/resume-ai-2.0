"""
数据库连接管理模块

【文件作用】
- 提供MySQL数据库的连接管理功能
- 支持同步和异步两种连接方式
- 实现连接池管理，提高数据库访问效率

【方法列表】
- DatabaseConnection.get_connection(): 获取同步数据库连接
- DatabaseConnection.close_connection(conn): 关闭同步数据库连接
- AsyncDatabaseConnection.get_pool(): 获取异步数据库连接池
- AsyncDatabaseConnection.get_connection(): 获取异步数据库连接
- AsyncDatabaseConnection.close_connection(conn): 关闭异步数据库连接
- AsyncDatabaseConnection.close_pool(): 关闭异步数据库连接池

【调用示例】
```python
# 同步连接
from api.database.connection import DatabaseConnection

conn = DatabaseConnection.get_connection()
try:
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM members")
    result = cursor.fetchall()
finally:
    DatabaseConnection.close_connection(conn)

# 异步连接
from api.database.connection import AsyncDatabaseConnection

conn = await AsyncDatabaseConnection.get_connection()
try:
    cursor = await conn.cursor()
    await cursor.execute("SELECT * FROM members")
    result = await cursor.fetchall()
finally:
    await AsyncDatabaseConnection.close_connection(conn)
```

【调用方】
- 所有需要访问数据库的服务层
- 数据库初始化模块
- 数据库迁移脚本

【核心功能】
- 数据库连接管理
- 连接池管理
- 连接生命周期管理

【依赖项】
- pymysql: MySQL同步驱动
- aiomysql: MySQL异步驱动
- config.Config: 数据库配置
- utils.logger: 日志记录

【配置项】
- DATABASE_HOST: 数据库主机地址
- DATABASE_PORT: 数据库端口
- DATABASE_USER: 数据库用户名
- DATABASE_PASSWORD: 数据库密码
- DATABASE_NAME: 数据库名称
"""

from typing import Optional
from ...config import Config
from ...utils.logger import get_logger

logger = get_logger(__name__)

# 导入 MySQL 驱动
import aiomysql
import pymysql


class DatabaseConnection:
    """
    数据库连接管理类
    仅支持 MySQL 数据库
    """
    
    _mysql_pool = None
    
    @staticmethod
    def get_connection():
        """
        获取 MySQL 数据库连接
        
        【作用】
        - 创建并返回一个MySQL数据库连接
        - 使用配置文件中的数据库参数
        - 记录连接成功或失败的日志
        
        【参数】
        - 无
        
        【返回值】
        - pymysql.Connection: 数据库连接对象
        
        【异常】
        - Exception: 数据库连接失败时抛出
        """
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
        """
        关闭数据库连接
        
        【作用】
        - 安全关闭数据库连接
        - 记录关闭成功或失败的日志
        
        【参数】
        - conn: pymysql.Connection - 数据库连接对象
        
        【返回值】
        - None
        
        【异常】
        - 无
        """
        if conn:
            try:
                conn.close()
                logger.info("DATABASE_CONNECTION_CLOSED")
            except Exception as e:
                logger.warning(f"DATABASE_CONNECTION_CLOSE_ERROR error={str(e)}")


class AsyncDatabaseConnection:
    """
    异步数据库连接管理类
    用于支持 FastAPI 的异步操作
    """
    
    _pool = None
    
    @staticmethod
    async def get_pool():
        """
        获取 MySQL 连接池
        
        【作用】
        - 创建或获取MySQL异步连接池
        - 单例模式，确保全局只有一个连接池
        - 配置连接池参数，优化性能
        
        【参数】
        - 无
        
        【返回值】
        - aiomysql.Pool: 数据库连接池对象
        
        【异常】
        - Exception: 连接池创建失败时抛出
        """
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
                    autocommit=False
                )
                logger.info(f"DATABASE_POOL_CREATED host={Config.DATABASE_HOST} port={Config.DATABASE_PORT} db={Config.DATABASE_NAME}")
            except Exception as e:
                logger.error(f"DATABASE_POOL_CREATE_ERROR error={str(e)}")
                raise
        
        return AsyncDatabaseConnection._pool
    
    @staticmethod
    async def get_connection():
        """
        获取异步数据库连接
        
        【作用】
        - 从连接池中获取一个数据库连接
        - 记录连接获取日志
        
        【参数】
        - 无
        
        【返回值】
        - aiomysql.Connection: 数据库连接对象
        
        【异常】
        - Exception: 获取连接失败时抛出
        """
        pool = await AsyncDatabaseConnection.get_pool()
        conn = await pool.acquire()
        logger.info("DATABASE_CONNECTION_ACQUIRED")
        return conn
    
    @staticmethod
    async def close_connection(conn):
        """
        关闭异步数据库连接
        
        【作用】
        - 将连接释放回连接池
        - 记录连接释放日志
        
        【参数】
        - conn: aiomysql.Connection - 数据库连接对象
        
        【返回值】
        - 无
        
        【异常】
        - 无
        """
        if AsyncDatabaseConnection._pool:
            try:
                AsyncDatabaseConnection._pool.release(conn)
                logger.info("DATABASE_CONNECTION_RELEASED")
            except Exception as e:
                logger.warning(f"DATABASE_CONNECTION_RELEASE_ERROR error={str(e)}")
    
    @staticmethod
    async def close_pool():
        """
        关闭连接池
        
        【作用】
        - 关闭整个连接池
        - 释放所有数据库连接资源
        - 记录关闭成功或失败的日志
        
        【参数】
        - 无
        
        【返回值】
        - 无
        
        【异常】
        - Exception: 关闭连接池失败时抛出
        """
        if AsyncDatabaseConnection._pool:
            try:
                AsyncDatabaseConnection._pool.close()
                await AsyncDatabaseConnection._pool.wait_closed()
                AsyncDatabaseConnection._pool = None
                logger.info("DATABASE_POOL_CLOSED")
            except Exception as e:
                logger.error(f"DATABASE_POOL_CLOSE_ERROR error={str(e)}")
                raise
