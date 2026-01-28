"""
API路由实现
定义所有RESTful API端点
"""
import logging
from typing import Optional, List
from fastapi import APIRouter, HTTPException, Depends, Query
import sqlite3

from .models import (
    EventResponse,
    MarketResponse,
    TradeResponse
)
from ..db.store import (
    fetch_event_by_slug,
    fetch_market_by_slug,
    fetch_markets_by_event_id,
    fetch_trades_for_market,
    fetch_trades_by_token_id
)

logger = logging.getLogger(__name__)

# 创建路由器
router = APIRouter()


def get_db_connection():
    """
    数据库连接依赖注入
    这个函数会被FastAPI的依赖注入系统调用
    """
    from ..config import settings
    from ..db.schema import init_db

    conn = init_db(settings.DB_PATH, reset=False)
    try:
        yield conn
    finally:
        conn.close()


@router.get("/events/{slug}", response_model=EventResponse)
def get_event(
    slug: str,
    conn: sqlite3.Connection = Depends(get_db_connection)
):
    """
    获取事件信息

    Args:
        slug: 事件slug标识符

    Returns:
        事件详细信息
    """
    event = fetch_event_by_slug(conn, slug)

    if not event:
        raise HTTPException(status_code=404, detail=f"Event not found: {slug}")

    return EventResponse(**event)


@router.get("/events/{slug}/markets", response_model=List[MarketResponse])
def get_event_markets(
    slug: str,
    conn: sqlite3.Connection = Depends(get_db_connection)
):
    """
    获取事件下的所有市场

    Args:
        slug: 事件slug标识符

    Returns:
        市场列表
    """
    event = fetch_event_by_slug(conn, slug)

    if not event:
        raise HTTPException(status_code=404, detail=f"Event not found: {slug}")

    markets = fetch_markets_by_event_id(conn, event['id'])
    responses: List[MarketResponse] = []
    for market in markets:
        payload = dict(market)
        payload["market_id"] = payload.get("id")
        responses.append(MarketResponse(**payload))
    return responses


@router.get("/markets/{slug}", response_model=MarketResponse)
def get_market(
    slug: str,
    conn: sqlite3.Connection = Depends(get_db_connection)
):
    """
    获取市场信息

    Args:
        slug: 市场slug标识符

    Returns:
        市场详细信息
    """
    market = fetch_market_by_slug(conn, slug)

    if not market:
        raise HTTPException(status_code=404, detail=f"Market not found: {slug}")

    payload = dict(market)
    payload["market_id"] = payload.get("id")
    return MarketResponse(**payload)


@router.get("/markets/{slug}/trades", response_model=List[TradeResponse])
def get_market_trades(
    slug: str,
    limit: int = Query(default=100, ge=1, le=1000),
    cursor: int = Query(default=0, ge=0, alias="cursor"),
    from_block: Optional[int] = Query(default=None, ge=0, alias="fromBlock"),
    to_block: Optional[int] = Query(default=None, ge=0, alias="toBlock"),
    conn: sqlite3.Connection = Depends(get_db_connection)
):
    """
    获取市场的交易记录

    Args:
        slug: 市场slug标识符
        limit: 返回条数限制（1-1000）
        cursor: 分页偏移量
        from_block: 起始区块（可选）
        to_block: 结束区块（可选）

    Returns:
        交易记录列表及分页信息
    """
    # 先查询市场
    market = fetch_market_by_slug(conn, slug)

    if not market:
        raise HTTPException(status_code=404, detail=f"Market not found: {slug}")

    market_id = market['id']

    # 查询交易记录
    trades = fetch_trades_for_market(
        conn,
        market_id,
        limit=limit,
        offset=cursor,
        from_block=from_block,
        to_block=to_block
    )

    responses: List[TradeResponse] = []
    for trade in trades:
        payload = dict(trade)
        payload["trade_id"] = payload.get("id")
        responses.append(TradeResponse(**payload))
    return responses


@router.get("/tokens/{token_id}/trades", response_model=List[TradeResponse])
def get_token_trades(
    token_id: str,
    limit: int = Query(default=100, ge=1, le=1000),
    cursor: int = Query(default=0, ge=0, alias="cursor"),
    conn: sqlite3.Connection = Depends(get_db_connection)
):
    """
    获取特定token的交易记录

    Args:
        token_id: Token ID（十进制字符串）
        limit: 返回条数限制（1-1000）
        cursor: 分页偏移量

    Returns:
        交易记录列表及分页信息
    """
    # 查询交易记录
    trades = fetch_trades_by_token_id(
        conn,
        token_id,
        limit=limit,
        offset=cursor
    )
    responses: List[TradeResponse] = []
    for trade in trades:
        payload = dict(trade)
        payload["trade_id"] = payload.get("id")
        responses.append(TradeResponse(**payload))
    return responses
