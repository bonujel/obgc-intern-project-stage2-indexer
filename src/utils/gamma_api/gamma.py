"""
Gamma API集成模块

与Polymarket的Gamma API交互,获取市场元数据
"""

import os
import requests
from typing import Optional, Dict, Any, List
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# Gamma API基础URL
GAMMA_API_BASE_URL = os.getenv("GAMMA_API_URL", "https://gamma-api.polymarket.com")


def fetch_event_by_slug(base_url: str, slug: str) -> Dict[str, Any]:
    """
    通过slug获取事件信息

    Args:
        base_url: Gamma API基础URL
        slug: 事件slug标识符

    Returns:
        事件信息字典

    Raises:
        requests.HTTPError: API请求失败
        ValueError: 未找到匹配的事件
    """
    # Gamma API 使用查询参数格式 /events?slug=xxx
    url = f"{base_url}/events"
    params = {"slug": slug}
    response = requests.get(url, params=params)
    response.raise_for_status()

    events = response.json()

    # API 返回列表，取第一个匹配的事件
    if isinstance(events, list) and len(events) > 0:
        return events[0]
    elif isinstance(events, dict):
        return events
    else:
        raise ValueError(f"Event with slug '{slug}' not found")


def fetch_market_by_slug(base_url: str, slug: str) -> Dict[str, Any]:
    """
    通过slug获取市场信息

    Args:
        base_url: Gamma API基础URL
        slug: 市场slug标识符

    Returns:
        市场信息字典,包含conditionId、tokens等

    Raises:
        requests.HTTPError: API请求失败
        ValueError: 未找到匹配的市场
    """
    # Gamma API的/markets/{id}端点需要数字ID而非slug
    # 因此需要先通过markets列表查询找到对应的市场
    url = f"{base_url}/markets"
    params = {"limit": 100, "closed": False}
    response = requests.get(url, params=params)
    response.raise_for_status()
    markets = response.json()

    # 查找匹配slug的市场
    for market in markets:
        if market.get("slug") == slug:
            return market

    # 如果在活跃市场中没找到，尝试查询已关闭的市场
    params["closed"] = True
    response = requests.get(url, params=params)
    response.raise_for_status()
    markets = response.json()

    for market in markets:
        if market.get("slug") == slug:
            return market

    raise ValueError(f"Market with slug '{slug}' not found")


def fetch_market_by_condition_or_tokens(
    base_url: str,
    condition_id: Optional[str] = None,
    token_ids: Optional[List[str]] = None
) -> Optional[Dict[str, Any]]:
    """
    通过conditionId或tokenIds查找市场

    Args:
        base_url: Gamma API基础URL
        condition_id: 条件ID
        token_ids: Token ID列表

    Returns:
        市场信息字典,如果未找到返回None
    """
    # 构建查询参数
    params = {}
    if condition_id:
        params['condition_id'] = condition_id
    if token_ids:
        params['token_ids'] = ','.join(token_ids)

    if not params:
        raise ValueError("Must provide either condition_id or token_ids")

    url = f"{base_url}/markets"
    response = requests.get(url, params=params)

    if response.status_code == 404:
        return None

    response.raise_for_status()
    data = response.json()

    # API可能返回列表,取第一个结果
    if isinstance(data, list) and len(data) > 0:
        return data[0]
    elif isinstance(data, dict):
        return data
    else:
        return None


def get_market_tokens(market_data: Dict[str, Any]) -> tuple[str, str]:
    """
    从市场数据中提取YES/NO TokenId

    Args:
        market_data: Gamma API返回的市场数据

    Returns:
        (yes_token_id, no_token_id) 元组
    """
    # Gamma API中的clobTokenIds字段包含YES/NO TokenId
    tokens = market_data.get('clobTokenIds', [])

    # 如果tokens是字符串（JSON格式），需要解析
    if isinstance(tokens, str):
        import json
        tokens = json.loads(tokens)

    if len(tokens) >= 2:
        return tokens[0], tokens[1]
    else:
        raise ValueError("Market data does not contain valid clobTokenIds")


def get_market_condition_id(market_data: Dict[str, Any]) -> str:
    """
    从市场数据中提取conditionId

    Args:
        market_data: Gamma API返回的市场数据

    Returns:
        conditionId字符串
    """
    condition_id = market_data.get('conditionId')
    if not condition_id:
        raise ValueError("Market data does not contain conditionId")
    return condition_id
