"""
数据库Schema定义和初始化
"""
import sqlite3
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def init_db(db_path: str, reset: bool = False) -> sqlite3.Connection:
    """
    初始化数据库，创建所有必要的表和索引

    Args:
        db_path: 数据库文件路径
        reset: 是否重置数据库（删除所有表）

    Returns:
        数据库连接对象
    """
    # 确保数据目录存在
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    # 连接数据库
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row  # 使查询结果可以通过列名访问

    # 如果需要重置，删除所有表
    if reset:
        logger.info(f"Resetting database: {db_path}")
        cursor = conn.cursor()
        cursor.execute("DROP TABLE IF EXISTS trades")
        cursor.execute("DROP TABLE IF EXISTS markets")
        cursor.execute("DROP TABLE IF EXISTS events")
        cursor.execute("DROP TABLE IF EXISTS sync_state")
        conn.commit()

    # 创建表
    _create_events_table(conn)
    _create_markets_table(conn)
    _create_trades_table(conn)
    _create_sync_state_table(conn)

    logger.info(f"Database initialized: {db_path}")
    return conn


def _create_events_table(conn: sqlite3.Connection):
    """创建events表"""
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slug VARCHAR(255) UNIQUE NOT NULL,
            title TEXT,
            description TEXT,
            neg_risk BOOLEAN DEFAULT 0,
            status VARCHAR(50),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # 创建索引
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_events_slug ON events(slug)
    """)

    conn.commit()
    logger.debug("Events table created")


def _create_markets_table(conn: sqlite3.Connection):
    """创建markets表"""
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS markets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id INTEGER,
            slug VARCHAR(255) UNIQUE NOT NULL,
            condition_id VARCHAR(66) UNIQUE NOT NULL,
            question_id VARCHAR(66),
            oracle VARCHAR(42),
            collateral_token VARCHAR(42),
            yes_token_id VARCHAR(78) NOT NULL,
            no_token_id VARCHAR(78) NOT NULL,
            enable_neg_risk BOOLEAN DEFAULT 0,
            status VARCHAR(50),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (event_id) REFERENCES events(id)
        )
    """)

    # 创建索引
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_markets_slug ON markets(slug)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_markets_condition_id ON markets(condition_id)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_markets_yes_token_id ON markets(yes_token_id)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_markets_no_token_id ON markets(no_token_id)
    """)

    conn.commit()
    logger.debug("Markets table created")


def _create_trades_table(conn: sqlite3.Connection):
    """创建trades表"""
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            market_id INTEGER NOT NULL,
            tx_hash VARCHAR(66) NOT NULL,
            log_index INTEGER NOT NULL,
            block_number INTEGER NOT NULL,
            timestamp TIMESTAMP NOT NULL,
            maker VARCHAR(42) NOT NULL,
            taker VARCHAR(42) NOT NULL,
            side VARCHAR(10) NOT NULL,
            outcome VARCHAR(10) NOT NULL,
            price DECIMAL(20, 10) NOT NULL,
            size DECIMAL(30, 10) NOT NULL,
            token_id VARCHAR(78) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (market_id) REFERENCES markets(id),
            UNIQUE(tx_hash, log_index)
        )
    """)

    # 创建索引
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_trades_market_id ON trades(market_id)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_trades_tx_hash ON trades(tx_hash)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_trades_token_id ON trades(token_id)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_trades_timestamp ON trades(timestamp)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_trades_block_number ON trades(block_number)
    """)

    conn.commit()
    logger.debug("Trades table created")


def _create_sync_state_table(conn: sqlite3.Connection):
    """创建sync_state表"""
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sync_state (
            key VARCHAR(50) PRIMARY KEY,
            last_block INTEGER NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    logger.debug("Sync_state table created")
