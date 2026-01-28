"""
数据库访问层
提供CRUD操作函数
"""
import sqlite3
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)


# ==================== Events ====================

def upsert_event(conn: sqlite3.Connection, event_data: Dict[str, Any]) -> int:
    """
    插入或更新事件信息

    Args:
        conn: 数据库连接
        event_data: 事件数据字典

    Returns:
        事件ID
    """
    cursor = conn.cursor()

    # 检查是否已存在
    cursor.execute("SELECT id FROM events WHERE slug = ?", (event_data['slug'],))
    existing = cursor.fetchone()

    if existing:
        # 更新
        cursor.execute("""
            UPDATE events
            SET title = ?, description = ?, neg_risk = ?, status = ?, updated_at = CURRENT_TIMESTAMP
            WHERE slug = ?
        """, (
            event_data.get('title'),
            event_data.get('description'),
            event_data.get('neg_risk', False),
            event_data.get('status', 'active'),
            event_data['slug']
        ))
        conn.commit()
        return existing[0]
    else:
        # 插入
        cursor.execute("""
            INSERT INTO events (slug, title, description, neg_risk, status)
            VALUES (?, ?, ?, ?, ?)
        """, (
            event_data['slug'],
            event_data.get('title'),
            event_data.get('description'),
            event_data.get('neg_risk', False),
            event_data.get('status', 'active')
        ))
        conn.commit()
        return cursor.lastrowid


def fetch_event_by_slug(conn: sqlite3.Connection, slug: str) -> Optional[Dict[str, Any]]:
    """根据slug查询事件"""
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM events WHERE slug = ?", (slug,))
    row = cursor.fetchone()
    return dict(row) if row else None


# ==================== Markets ====================

def upsert_market(conn: sqlite3.Connection, market_data: Dict[str, Any]) -> int:
    """
    插入或更新市场信息

    Args:
        conn: 数据库连接
        market_data: 市场数据字典

    Returns:
        市场ID
    """
    cursor = conn.cursor()

    # 检查是否已存在（通过condition_id）
    cursor.execute("SELECT id FROM markets WHERE condition_id = ?", (market_data['condition_id'],))
    existing = cursor.fetchone()

    if existing:
        # 更新
        cursor.execute("""
            UPDATE markets
            SET slug = ?, question_id = ?, oracle = ?, collateral_token = ?,
                yes_token_id = ?, no_token_id = ?, enable_neg_risk = ?,
                status = ?, updated_at = CURRENT_TIMESTAMP
            WHERE condition_id = ?
        """, (
            market_data['slug'],
            market_data.get('question_id'),
            market_data.get('oracle'),
            market_data.get('collateral_token'),
            market_data['yes_token_id'],
            market_data['no_token_id'],
            market_data.get('enable_neg_risk', False),
            market_data.get('status', 'active'),
            market_data['condition_id']
        ))
        conn.commit()
        return existing[0]
    else:
        # 插入
        cursor.execute("""
            INSERT INTO markets (
                event_id, slug, condition_id, question_id, oracle,
                collateral_token, yes_token_id, no_token_id,
                enable_neg_risk, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            market_data.get('event_id'),
            market_data['slug'],
            market_data['condition_id'],
            market_data.get('question_id'),
            market_data.get('oracle'),
            market_data.get('collateral_token'),
            market_data['yes_token_id'],
            market_data['no_token_id'],
            market_data.get('enable_neg_risk', False),
            market_data.get('status', 'active')
        ))
        conn.commit()
        return cursor.lastrowid


def fetch_market_by_slug(conn: sqlite3.Connection, slug: str) -> Optional[Dict[str, Any]]:
    """根据slug查询市场"""
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM markets WHERE slug = ?", (slug,))
    row = cursor.fetchone()
    return dict(row) if row else None


def fetch_market_by_token_id(conn: sqlite3.Connection, token_id: str) -> Optional[Dict[str, Any]]:
    """根据token_id查询市场（匹配yes_token_id或no_token_id）"""
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM markets
        WHERE yes_token_id = ? OR no_token_id = ?
    """, (token_id, token_id))
    row = cursor.fetchone()
    return dict(row) if row else None


def fetch_markets_by_event_id(conn: sqlite3.Connection, event_id: int) -> List[Dict[str, Any]]:
    """根据event_id查询所有市场"""
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM markets WHERE event_id = ?", (event_id,))
    rows = cursor.fetchall()
    return [dict(row) for row in rows]


# ==================== Trades ====================

def insert_trades(conn: sqlite3.Connection, trades: List[Dict[str, Any]]) -> int:
    """
    批量插入交易记录（幂等）

    Args:
        conn: 数据库连接
        trades: 交易数据列表

    Returns:
        成功插入的记录数
    """
    if not trades:
        return 0

    cursor = conn.cursor()
    inserted_count = 0

    for trade in trades:
        try:
            cursor.execute("""
                INSERT INTO trades (
                    market_id, tx_hash, log_index, block_number, timestamp,
                    maker, taker, side, outcome, price, size, token_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                trade['market_id'],
                trade['tx_hash'],
                trade['log_index'],
                trade['block_number'],
                trade['timestamp'],
                trade['maker'],
                trade['taker'],
                trade['side'],
                trade['outcome'],
                trade['price'],
                trade['size'],
                trade['token_id']
            ))
            inserted_count += 1
        except sqlite3.IntegrityError:
            # 违反唯一约束，跳过（幂等）
            logger.debug(f"Trade already exists: {trade['tx_hash']}:{trade['log_index']}")
            continue

    conn.commit()
    logger.info(f"Inserted {inserted_count} trades")
    return inserted_count


def fetch_trades_for_market(
    conn: sqlite3.Connection,
    market_id: int,
    limit: int = 100,
    offset: int = 0,
    from_block: Optional[int] = None,
    to_block: Optional[int] = None
) -> List[Dict[str, Any]]:
    """
    查询市场的交易记录（分页）

    Args:
        conn: 数据库连接
        market_id: 市场ID
        limit: 返回条数限制
        offset: 偏移量
        from_block: 起始区块（可选）
        to_block: 结束区块（可选）

    Returns:
        交易记录列表
    """
    cursor = conn.cursor()

    # 构建查询
    query = "SELECT * FROM trades WHERE market_id = ?"
    params = [market_id]

    if from_block is not None:
        query += " AND block_number >= ?"
        params.append(from_block)

    if to_block is not None:
        query += " AND block_number <= ?"
        params.append(to_block)

    query += " ORDER BY block_number DESC, log_index DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    cursor.execute(query, params)
    rows = cursor.fetchall()
    return [dict(row) for row in rows]


def fetch_trades_by_token_id(
    conn: sqlite3.Connection,
    token_id: str,
    limit: int = 100,
    offset: int = 0
) -> List[Dict[str, Any]]:
    """根据token_id查询交易记录"""
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM trades
        WHERE token_id = ?
        ORDER BY block_number DESC, log_index DESC
        LIMIT ? OFFSET ?
    """, (token_id, limit, offset))
    rows = cursor.fetchall()
    return [dict(row) for row in rows]


def count_trades_for_market(
    conn: sqlite3.Connection,
    market_id: int,
    from_block: Optional[int] = None,
    to_block: Optional[int] = None
) -> int:
    """统计市场的交易记录总数"""
    cursor = conn.cursor()

    query = "SELECT COUNT(*) FROM trades WHERE market_id = ?"
    params = [market_id]

    if from_block is not None:
        query += " AND block_number >= ?"
        params.append(from_block)

    if to_block is not None:
        query += " AND block_number <= ?"
        params.append(to_block)

    cursor.execute(query, params)
    return cursor.fetchone()[0]


def count_trades_by_token_id(conn: sqlite3.Connection, token_id: str) -> int:
    """统计token的交易记录总数"""
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM trades WHERE token_id = ?", (token_id,))
    return cursor.fetchone()[0]


# ==================== Sync State ====================

def get_sync_state(conn: sqlite3.Connection, key: str) -> Optional[Dict[str, Any]]:
    """获取同步状态"""
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM sync_state WHERE key = ?", (key,))
    row = cursor.fetchone()
    return dict(row) if row else None


def update_sync_state(conn: sqlite3.Connection, key: str, last_block: int):
    """更新同步状态"""
    cursor = conn.cursor()

    # 检查是否已存在
    cursor.execute("SELECT key FROM sync_state WHERE key = ?", (key,))
    existing = cursor.fetchone()

    if existing:
        cursor.execute("""
            UPDATE sync_state
            SET last_block = ?, updated_at = CURRENT_TIMESTAMP
            WHERE key = ?
        """, (last_block, key))
    else:
        cursor.execute("""
            INSERT INTO sync_state (key, last_block)
            VALUES (?, ?)
        """, (key, last_block))

    conn.commit()
    logger.debug(f"Updated sync state: {key} = {last_block}")
