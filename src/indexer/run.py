"""
索引器主运行逻辑
整合Market Discovery和Trades Indexer
"""
import logging
from typing import Dict, Any, Optional
from web3 import Web3

from ..config.settings import RPC_URL
from .market_discovery import discover_markets_for_event, discover_single_market
from .trades_indexer import index_trades, index_transaction_trades

logger = logging.getLogger(__name__)


def run_indexer(
    conn,
    from_block: Optional[int] = None,
    to_block: Optional[int] = None,
    tx_hash: Optional[str] = None,
    event_slug: Optional[str] = None,
    market_slug: Optional[str] = None
) -> Dict[str, Any]:
    """
    运行索引器主流程

    Args:
        conn: 数据库连接
        from_block: 起始区块（可选）
        to_block: 结束区块（可选）
        tx_hash: 交易哈希（可选，用于索引单个交易）
        event_slug: 事件slug（可选，用于Market Discovery）
        market_slug: 市场slug（可选，用于单个市场发现）

    Returns:
        索引结果字典
    """
    result = {
        'market_discovery': None,
        'trades_indexing': None
    }

    try:
        # 1. Market Discovery（如果指定了event_slug或market_slug）
        if event_slug:
            logger.info(f"Running Market Discovery for event: {event_slug}")
            discovery_result = discover_markets_for_event(conn, event_slug)
            result['market_discovery'] = discovery_result

        elif market_slug:
            logger.info(f"Running Market Discovery for market: {market_slug}")
            discovery_result = discover_single_market(conn, market_slug)
            result['market_discovery'] = discovery_result

        # 2. Trades Indexing
        if tx_hash:
            # 索引单个交易
            logger.info(f"Indexing single transaction: {tx_hash}")
            indexing_result = index_transaction_trades(conn, tx_hash, event_slug)
            result['trades_indexing'] = indexing_result

        elif from_block is not None and to_block is not None:
            # 索引区块范围
            logger.info(f"Indexing block range: {from_block} to {to_block}")
            indexing_result = index_trades(conn, from_block, to_block, event_slug)
            result['trades_indexing'] = indexing_result

        elif tx_hash is None and from_block is None:
            # 如果只做Market Discovery，不索引交易
            logger.info("Market Discovery completed, no trades indexing requested")

        return result

    except Exception as e:
        logger.error(f"Indexer run failed: {e}")
        raise


def get_block_from_tx(tx_hash: str) -> int:
    """
    从交易哈希获取区块号

    Args:
        tx_hash: 交易哈希

    Returns:
        区块号
    """
    w3 = Web3(Web3.HTTPProvider(RPC_URL))
    try:
        receipt = w3.eth.get_transaction_receipt(tx_hash)
        return receipt['blockNumber']
    except Exception as e:
        logger.error(f"Failed to get block number from tx {tx_hash}: {e}")
        raise
