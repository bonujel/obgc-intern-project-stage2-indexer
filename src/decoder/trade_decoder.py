"""
交易解码器 (Trade Decoder)

解析Polymarket链上交易日志,提取OrderFilled事件详情
"""

import os
import json
import argparse
from dataclasses import dataclass
from decimal import Decimal
from typing import List
from web3 import Web3
from eth_abi import decode
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 常量
USDC_DECIMALS = 6
CTF_EXCHANGE = "0x4bFb41d5B3570DeFd03C39a9A4D8dE6Bd8B8982E"
NEGRISK_CTF_EXCHANGE = "0xC5d563A36AE78145C45a50134d48A1215220f80a"

# OrderFilled事件签名
# event OrderFilled(bytes32 indexed orderHash, address indexed maker, address indexed taker,
#                   uint256 makerAssetId, uint256 takerAssetId, uint256 makerAmountFilled,
#                   uint256 takerAmountFilled, uint256 fee)
ORDER_FILLED_TOPIC = "0xd0a08e8c493f9c94f29311604c9de1b4e8c8d4c06bd0c789af57f2d65bfec0f6"


@dataclass(frozen=True)
class Trade:
    """交易数据结构"""
    tx_hash: str
    log_index: int
    exchange: str
    order_hash: str
    maker: str
    taker: str
    maker_asset_id: str
    taker_asset_id: str
    maker_amount: str
    taker_amount: str
    fee: str
    price: str
    token_id: str
    side: str


def get_web3_provider() -> Web3:
    """获取Web3提供者"""
    rpc_url = os.getenv("RPC_URL")
    if not rpc_url:
        raise ValueError("RPC_URL not set in .env file")
    return Web3(Web3.HTTPProvider(rpc_url))


def format_price(value: Decimal) -> str:
    """
    将Decimal价格格式化为易读字符串。

    目标：
    - 避免科学计数法
    - 去掉多余的尾随0
    - 保留至少一位小数（如 1 -> 1.0）
    """
    # 使用定点格式避免科学计数法
    text = format(value, 'f')
    if '.' in text:
        text = text.rstrip('0').rstrip('.')
    if '.' not in text:
        text = text + '.0'
    return text


def parse_order_filled_log(log: dict, tx_hash: str) -> Trade:
    """
    解析OrderFilled日志

    Args:
        log: 日志对象
        tx_hash: 交易哈希

    Returns:
        Trade对象
    """
    # 提取indexed参数 (topics)
    order_hash = log['topics'][1].hex()
    maker = '0x' + log['topics'][2].hex()[-40:]  # 提取地址(最后20字节)
    taker = '0x' + log['topics'][3].hex()[-40:]

    # 解码非indexed参数 (data)
    # (uint256 makerAssetId, uint256 takerAssetId, uint256 makerAmountFilled,
    #  uint256 takerAmountFilled, uint256 fee)
    data_hex = log['data'].hex() if hasattr(log['data'], 'hex') else log['data']
    if data_hex.startswith('0x'):
        data_hex = data_hex[2:]
    data = bytes.fromhex(data_hex)
    decoded = decode(
        ['uint256', 'uint256', 'uint256', 'uint256', 'uint256'],
        data
    )

    maker_asset_id = decoded[0]
    taker_asset_id = decoded[1]
    maker_amount = decoded[2]
    taker_amount = decoded[3]
    fee = decoded[4]

    # 计算价格和方向
    if maker_asset_id == 0:  # maker出USDC,买入token
        price = (
            Decimal(maker_amount) / Decimal(taker_amount)
            if taker_amount > 0 else Decimal(0)
        )
        # 规范要求 token_id 为非零 assetId 的十进制字符串
        token_id = str(taker_asset_id)
        side = "BUY"
    else:  # maker出token,卖出token
        price = (
            Decimal(taker_amount) / Decimal(maker_amount)
            if maker_amount > 0 else Decimal(0)
        )
        token_id = str(maker_asset_id)
        side = "SELL"

    return Trade(
        tx_hash=tx_hash,
        log_index=log['logIndex'],
        exchange=log['address'],
        order_hash=order_hash,
        maker=maker,
        taker=taker,
        maker_asset_id=str(maker_asset_id),
        taker_asset_id=str(taker_asset_id),
        maker_amount=str(maker_amount),
        taker_amount=str(taker_amount),
        fee=str(fee),
        price=format_price(price),
        token_id=token_id,
        side=side
    )


def decode_transaction(tx_hash: str) -> List[Trade]:
    """
    解码交易中的所有OrderFilled事件

    Args:
        tx_hash: 交易哈希

    Returns:
        Trade对象列表
    """
    w3 = get_web3_provider()

    # 获取交易回执
    receipt = w3.eth.get_transaction_receipt(tx_hash)

    trades = []
    exchange_addresses = {
        CTF_EXCHANGE.lower(),
        NEGRISK_CTF_EXCHANGE.lower()
    }

    for log in receipt['logs']:
        # 检查是否是OrderFilled事件
        if (len(log['topics']) > 0 and
            '0x' + log['topics'][0].hex() == ORDER_FILLED_TOPIC and
            log['address'].lower() in exchange_addresses):

            # 过滤掉taker == exchange的重复日志
            trade = parse_order_filled_log(log, tx_hash)
            if trade.taker.lower() != log['address'].lower():
                trades.append(trade)

    return trades


def main():
    """命令行入口"""
    parser = argparse.ArgumentParser(description='Decode Polymarket trade transactions')
    parser.add_argument('--tx-hash', required=True, help='Transaction hash to decode')
    parser.add_argument('--output', help='Output JSON file path (optional)')

    args = parser.parse_args()

    try:
        # 解码交易
        trades = decode_transaction(args.tx_hash)

        # 转换为字典列表（严格对齐验收字段，避免多余字段影响比对）
        output_fields = [
            "tx_hash",
            "log_index",
            "exchange",
            "maker",
            "taker",
            "maker_asset_id",
            "taker_asset_id",
            "maker_amount",
            "taker_amount",
            "price",
            "token_id",
            "side",
        ]
        trades_data = [
            {field: getattr(trade, field) for field in output_fields}
            for trade in trades
        ]

        # 输出结果
        if args.output:
            with open(args.output, 'w') as f:
                json.dump(trades_data, f, indent=2)
            print(f"Trades saved to {args.output}")
        else:
            print(json.dumps(trades_data, indent=2))

    except Exception as e:
        print(f"Error: {e}")
        raise


if __name__ == "__main__":
    main()
