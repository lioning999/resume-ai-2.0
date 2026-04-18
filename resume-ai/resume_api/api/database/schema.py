"""
数据库表结构管理模块

【文件作用】
- 负责MySQL数据库表的创建和初始化
- 定义会员表和订单表的表结构
- 提供数据库表初始化入口函数

【方法列表】
- init_mysql_tables(): 初始化MySQL表结构

【调用示例】
```python
# 初始化数据库表
from api.database.schema import init_mysql_tables

init_mysql_tables()
```

【调用方】
- 应用启动脚本
- 数据库迁移脚本
- 开发环境初始化脚本

【核心功能】
- 创建会员表（members）
- 创建订单表（orders）
- 表结构初始化

【依赖项】
- api.database.connection: 数据库连接管理
- utils.logger: 日志记录

【配置项】
- 无特殊配置项，表结构为固定定义
"""

from .connection import DatabaseConnection
from ...utils.logger import get_logger

logger = get_logger(__name__)

def init_mysql_tables():
    """
    初始化 MySQL 表结构
    
    【作用】
    - 创建会员表（members），存储用户会员信息和次数
    - 创建订单表（orders），存储支付订单信息
    - 使用事务确保表创建的原子性
    
    【参数】
    - 无
    
    【返回值】
    - 无
    
    【异常】
    - Exception: 表创建失败时抛出，事务自动回滚
    """
    conn = DatabaseConnection.get_connection()
    cursor = conn.cursor()
    
    try:
        # 创建会员表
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
        
        # 创建订单表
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
                status VARCHAR(20) DEFAULT 'pending' COMMENT '订单状态(pending/paid/cancelled)',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '订单创建时间',
                paid_at TIMESTAMP NULL COMMENT '订单支付时间',
                INDEX idx_orders_openid (openid),
                INDEX idx_orders_status (status),
                INDEX idx_orders_out_trade_no (out_trade_no)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
        ''')
        logger.info("订单表创建成功")
        
        conn.commit()
        logger.info("MySQL 表初始化完成")
    except Exception as e:
        conn.rollback()
        logger.error(f"MySQL 表初始化失败: {e}")
        raise
    finally:
        DatabaseConnection.close_connection(conn)