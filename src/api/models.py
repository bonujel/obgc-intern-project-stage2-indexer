"""
API响应模型
使用Pydantic定义API返回的数据结构
"""
from typing import List, Optional, Any
from datetime import datetime
from pydantic import BaseModel, Field, field_validator, ConfigDict


class EventResponse(BaseModel):
    """事件响应模型"""
    id: int
    slug: str
    title: Optional[str] = None
    description: Optional[str] = None
    neg_risk: bool = False
    status: str = "active"

    model_config = ConfigDict(from_attributes=True, extra="ignore")


class MarketResponse(BaseModel):
    """市场响应模型"""
    market_id: int
    slug: str
    condition_id: str
    question_id: Optional[str] = None
    oracle: Optional[str] = None
    collateral_token: str
    yes_token_id: str
    no_token_id: str
    status: str = "active"

    model_config = ConfigDict(from_attributes=True, extra="ignore")


class TradeResponse(BaseModel):
    """交易响应模型"""
    trade_id: int
    market_id: int
    tx_hash: str
    log_index: int
    block_number: int
    timestamp: datetime
    maker: str
    taker: str
    side: str  # BUY or SELL
    outcome: str  # YES or NO
    price: str
    size: str

    model_config = ConfigDict(from_attributes=True, extra="ignore")

    @field_validator('price', 'size', mode='before')
    @classmethod
    def coerce_to_string(cls, v: Any) -> str:
        """将数值类型转换为字符串"""
        return str(v) if v is not None else ""


class TradesListResponse(BaseModel):
    """交易列表响应模型"""
    trades: List[TradeResponse]
    total: int
    limit: int
    offset: int
