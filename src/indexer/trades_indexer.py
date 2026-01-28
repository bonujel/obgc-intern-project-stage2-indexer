"""
Trades Indexer模块
扫描区块链OrderFilled事件并索引交易记录
"""
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
from web3 import Web3
from web3.middleware import geth_poa_middleware
from decimal import Decimal

from ..config.settings import RPC_URL, BATCH_SIZE, LOGS_MAX_RANGE
from ..config.contracts import (
    get_exchange_addresses,
    ORDER_FILLED_SIGNATURE,
    get_contract_abi
)
from ..db.store import (
    insert_trades,
    fetch_market_by_token_id,
    update_sync_state,
    get_sync_state
)
from ..decoder.trade_decoder import parse_order_filled_log

logger = logging.getLogger(__name__)


def get_web3_instance() -> Web3:
    """获取Web3实例（支持Polygon POA链）"""
    w3 = Web3(Web3.HTTPProvider(RPC_URL))
    # Polygon使用POA共识，需要添加中间件处理extraData字段
    w3.middleware_onion.inject(geth_poa_middleware, layer=0)
    return w3


def fetch_block_timestamp(w3: Web3, block_number: int, cache: Dict[int, datetime]) -> datetime:
    """
    获取区块时间戳（带缓存）

    Args:
        w3: Web3实例
        block_number: 区块号
        cache: 时间戳缓存字典

    Returns:
        区块时间戳
    """
    if block_number in cache:
        return cache[block_number]

    try:
        block = w3.eth.get_block(block_number)
        timestamp = datetime.fromtimestamp(block['timestamp'])
        cache[block_number] = timestamp
        return timestamp
    except Exception as e:
        logger.error(f"Failed to fetch block {block_number}: {e}")
        # 返回当前时间作为fallback
        return datetime.now()


def fetch_logs_batch(
    w3: Web3,
    from_block: int,
    to_block: int,
    exchange_addresses: List[str]
) -> List[Dict[str, Any]]:
    """
    批量获取OrderFilled事件日志

    Args:
        w3: Web3实例
        from_block: 起始区块
        to_block: 结束区块
        exchange_addresses: Exchange合约地址列表

    Returns:
        日志列表
    """
    # 预先按最大区块跨度切分，避免RPC拒绝
    max_range = max(1, LOGS_MAX_RANGE)
    if from_block > to_block:
        return []
    if (to_block - from_block + 1) > max_range:
        mid = (from_block + to_block) // 2
        logger.info(f"Splitting range: {from_block}-{mid} and {mid+1}-{to_block}")
        logs1 = fetch_logs_batch(w3, from_block, mid, exchange_addresses)
        logs2 = fetch_logs_batch(w3, mid + 1, to_block, exchange_addresses)
        return logs1 + logs2

    try:
        filter_params = {
            'address': exchange_addresses,
            'topics': [ORDER_FILLED_SIGNATURE],
            'fromBlock': from_block,
            'toBlock': to_block
        }

        logs = w3.eth.get_logs(filter_params)
        logger.info(f"Fetched {len(logs)} logs from block {from_block} to {to_block}")
        return logs

    except Exception as e:
        logger.error(f"Error fetching logs from {from_block} to {to_block}: {e}")
        raise


def decode_and_classify_trade(
    conn,
    log: Dict[str, Any],
    tx_hash: str
) -> Optional[Dict[str, Any]]:
    """
    解码日志并分类到对应市场

    Args:
        conn: 数据库连接
        log: 日志对象
        tx_hash: 交易哈希

    Returns:
        交易数据字典，如果无法分类则返回None
    """
    try:
        # 解码OrderFilled事件
        trade = parse_order_filled_log(log, tx_hash)

        # 查找对应的市场
        token_id = trade.token_id
        market = fetch_market_by_token_id(conn, token_id)

        if not market:
            logger.warning(f"Market not found for token_id {token_id}")
            return None

        # 确定outcome（YES或NO）
        outcome = 'YES' if token_id == market['yes_token_id'] else 'NO'

        # 计算size（从amount转换）
        # 假设token amount已经是正确的精度
        size = str(Decimal(trade.taker_amount) / Decimal(10**6))  # USDC精度为6

        # 构建交易记录
        trade_dict = {
            'market_id': market['id'],
            'tx_hash': trade.tx_hash,
            'log_index': trade.log_index,
            'block_number': log['blockNumber'],
            'timestamp': None,  # 稍后填充
            'maker': trade.maker,
            'taker': trade.taker,
            'side': trade.side,
            'outcome': outcome,
            'price': trade.price,
            'size': size,
            'token_id': token_id
        }

        return trade_dict

    except Exception as e:
        logger.error(f"Failed to decode trade from log {log.get('logIndex', 'unknown')}: {e}")
        return None


def index_trades(
    conn,
    from_block: int,
    to_block: int,
    event_slug: Optional[str] = None
) -> Dict[str, Any]:
    """
    索引指定区块范围的交易

    Args:
        conn: 数据库连接
        from_block: 起始区块
        to_block: 结束区块
        event_slug: 可选的事件slug（用于触发Market Discovery）

    Returns:
        索引结果字典
    """
    logger.info(f"Indexing trades from block {from_block} to {to_block}")

    # 如果指定了event_slug，先执行Market Discovery
    if event_slug:
        from .market_discovery import discover_markets_for_event
        try:
            discover_markets_for_event(conn, event_slug)
        except Exception as e:
            logger.error(f"Market discovery failed: {e}")
            # 继续执行，可能市场已经存在

    # 获取Web3实例
    w3 = get_web3_instance()

    # 获取Exchange地址
    exchange_addresses = get_exchange_addresses()

    # 获取日志
    logs = fetch_logs_batch(w3, from_block, to_block, exchange_addresses)

    if not logs:
        logger.info("No logs found in the specified range")
        return {
            'from_block': from_block,
            'to_block': to_block,
            'inserted_trades': 0,
            'sample_trades': []
        }

    # 解码和分类交易
    trades = []
    for log in logs:
        tx_hash = log['transactionHash'].hex()
        trade_dict = decode_and_classify_trade(conn, log, tx_hash)
        if trade_dict:
            trades.append(trade_dict)

    if not trades:
        logger.info("No valid trades found")
        return {
            'from_block': from_block,
            'to_block': to_block,
            'inserted_trades': 0,
            'sample_trades': []
        }

    # 获取区块时间戳
    timestamp_cache = {}
    block_numbers = set(trade['block_number'] for trade in trades)
    for block_num in block_numbers:
        fetch_block_timestamp(w3, block_num, timestamp_cache)

    # 填充时间戳
    for trade in trades:
        trade['timestamp'] = timestamp_cache[trade['block_number']]

    # 批量插入交易
    inserted_count = insert_trades(conn, trades)

    # 更新同步状态
    update_sync_state(conn, 'trade_sync', to_block)

    logger.info(f"Indexed {inserted_count} trades")

    return {
        'from_block': from_block,
        'to_block': to_block,
        'inserted_trades': inserted_count,
        'sample_trades': trades[:5]  # 返回前5条作为样本
    }


def index_transaction_trades(
    conn,
    tx_hash: str,
    event_slug: Optional[str] = None
) -> Dict[str, Any]:
    """
    索引单个交易的所有OrderFilled事件

    Args:
        conn: 数据库连接
        tx_hash: 交易哈希
        event_slug: 可选的事件slug

    Returns:
        索引结果字典
    """
    logger.info(f"Indexing trades from transaction: {tx_hash}")

    # 如果指定了event_slug，先执行Market Discovery
    if event_slug:
        from .market_discovery import discover_markets_for_event
        try:
            discover_markets_for_event(conn, event_slug)
        except Exception as e:
            logger.error(f"Market discovery failed: {e}")

    # 获取Web3实例
    w3 = get_web3_instance()

    # 获取交易回执
    try:
        receipt = w3.eth.get_transaction_receipt(tx_hash)
    except Exception as e:
        logger.error(f"Failed to get transaction receipt: {e}")
        raise

    block_number = receipt['blockNumber']
    exchange_addresses = set(addr.lower() for addr in get_exchange_addresses())

    # 解码交易中的所有OrderFilled事件
    trades = []
    for log in receipt['logs']:
        # 检查是否是OrderFilled事件
        if (len(log['topics']) > 0 and
            log['topics'][0].hex() == ORDER_FILLED_SIGNATURE and
            log['address'].lower() in exchange_addresses):

            trade_dict = decode_and_classify_trade(conn, log, tx_hash)
            if trade_dict:
                trades.append(trade_dict)

    if not trades:
        logger.info("No valid trades found in transaction")
        return {
            'from_block': block_number,
            'to_block': block_number,
            'inserted_trades': 0,
            'sample_trades': []
        }

    # 获取区块时间戳
    timestamp_cache = {}
    timestamp = fetch_block_timestamp(w3, block_number, timestamp_cache)

    # 填充时间戳
    for trade in trades:
        trade['timestamp'] = timestamp

    # 批量插入交易
    inserted_count = insert_trades(conn, trades)

    logger.info(f"Indexed {inserted_count} trades from transaction")

    return {
        'from_block': block_number,
        'to_block': block_number,
        'inserted_trades': inserted_count,
        'sample_trades': trades[:5]
    }
