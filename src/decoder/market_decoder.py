"""
市场解码器 (Market Decoder)

解析Polymarket市场参数,计算YES/NO TokenId
"""

import os
import json
import argparse
from typing import Optional, Dict, Any
from dotenv import load_dotenv
from web3 import Web3
from eth_abi import decode as abi_decode

from ..ctf.derive import derive_binary_positions, compute_condition_id
from ..utils.gamma_api.gamma import (
    fetch_market_by_slug,
    get_market_tokens,
    get_market_condition_id,
    GAMMA_API_BASE_URL
)

# 加载环境变量
load_dotenv()

# 常量
USDC_ADDRESS = "0x2791Bca1f2de4661ED88A30C99A7a9449Aa84174"
UMA_ORACLE = "0x157Ce2d672854c848c9b79C49a8Cc6cc89176a49"

# ConditionPreparation 事件签名：
# ConditionPreparation(address oracle, bytes32 questionId, uint256 outcomeSlotCount, bytes32 conditionId)
CONDITION_PREPARATION_TOPIC = Web3.keccak(
    text="ConditionPreparation(address,bytes32,uint256,bytes32)"
).hex()


def get_web3_provider() -> Web3:
    """获取Web3提供者"""
    rpc_url = os.getenv("RPC_URL")
    if not rpc_url:
        raise ValueError("RPC_URL not set in .env file")
    return Web3(Web3.HTTPProvider(rpc_url))


def normalize_token_id(token_id: str) -> int:
    """
    将TokenId规范化为整数，兼容十进制与0x十六进制字符串。
    """
    if isinstance(token_id, int):
        return token_id
    if not isinstance(token_id, str):
        raise TypeError("token_id must be str or int")
    text = token_id.strip()
    if text.startswith("0x") or text.startswith("0X"):
        return int(text, 16)
    return int(text)


def token_id_to_decimal(token_id: str) -> str:
    """将TokenId转为十进制字符串，便于与Gamma clobTokenIds对齐。"""
    return str(normalize_token_id(token_id))


def extract_address_from_topic(topic) -> str:
    """从topic中提取地址（最后20字节）并转为checksum格式。"""
    raw = '0x' + topic.hex()[-40:]
    return Web3.to_checksum_address(raw)


def decode_market_from_gamma(market_slug: str) -> Dict[str, Any]:
    """
    从Gamma API获取市场信息

    Args:
        market_slug: 市场slug标识符

    Returns:
        包含市场完整信息的字典

    Note:
        根据stage1.md说明，当从Gamma API获取数据时，直接使用API返回的
        conditionId和tokenIds，因为API可能不提供完整的oracle等参数。
        只有在从ConditionPreparation日志解析时才需要重新计算TokenId。
    """
    # 从Gamma API获取市场数据
    base_url = os.getenv("GAMMA_API_URL", GAMMA_API_BASE_URL)
    market_data = fetch_market_by_slug(base_url, market_slug)

    # 提取关键信息
    condition_id = get_market_condition_id(market_data)
    gamma_yes, gamma_no = get_market_tokens(market_data)

    # 从市场数据中提取oracle和questionId（如果有）
    # 注意: Gamma API的字段名是questionID（大写ID），且可能不提供oracle
    oracle = market_data.get('oracle', UMA_ORACLE)
    question_id = market_data.get('questionID', market_data.get('questionId', None))

    # 直接使用Gamma API返回的tokenIds（十进制字符串格式）
    # 这是推荐的方式，因为API已经提供了正确的tokenIds
    yes_token_id = token_id_to_decimal(gamma_yes)
    no_token_id = token_id_to_decimal(gamma_no)

    # 构建返回结果
    result = {
        "conditionId": condition_id,
        "oracle": oracle,
        "questionId": question_id,
        "outcomeSlotCount": 2,
        "collateralToken": USDC_ADDRESS,
        "yesTokenId": yes_token_id,
        "noTokenId": no_token_id
    }

    return result


def decode_market_from_log(tx_hash: str, log_index: int) -> Dict[str, Any]:
    """
    从ConditionPreparation日志解析市场参数

    Args:
        tx_hash: 包含ConditionPreparation事件的交易哈希
        log_index: 日志索引

    Returns:
        包含市场信息的字典

    """
    w3 = get_web3_provider()
    receipt = w3.eth.get_transaction_receipt(tx_hash)

    # 定位指定 log_index 的日志
    target_log = None
    for log in receipt['logs']:
        if log['logIndex'] == log_index:
            target_log = log
            break

    if target_log is None:
        raise ValueError(f"log_index {log_index} not found in transaction {tx_hash}")

    # 校验事件类型
    topic0 = '0x' + target_log['topics'][0].hex()
    if topic0.lower() != CONDITION_PREPARATION_TOPIC.lower():
        raise ValueError(
            "Target log is not ConditionPreparation event: "
            f"expected {CONDITION_PREPARATION_TOPIC}, got {topic0}"
        )

    oracle: Optional[str] = None
    question_id: Optional[str] = None
    condition_id: Optional[str] = None
    outcome_slot_count: Optional[int] = None

    # 优先从 topics 读取 indexed 字段
    if len(target_log['topics']) >= 2:
        oracle = extract_address_from_topic(target_log['topics'][1])
    if len(target_log['topics']) >= 3:
        question_id = target_log['topics'][2].hex()
    if len(target_log['topics']) >= 4:
        condition_id = target_log['topics'][3].hex()

    # 解码 data（通常包含 outcomeSlotCount，某些实现可能包含全部字段）
    data_hex = (
        target_log['data'].hex()
        if hasattr(target_log['data'], 'hex')
        else target_log['data']
    )
    if data_hex.startswith('0x'):
        data_hex = data_hex[2:]
    data_bytes = bytes.fromhex(data_hex) if data_hex else b''

    if len(data_bytes) == 32:
        outcome_slot_count = int(abi_decode(['uint256'], data_bytes)[0])
    elif len(data_bytes) == 128:
        decoded = abi_decode(
            ['address', 'bytes32', 'uint256', 'bytes32'],
            data_bytes
        )
        if oracle is None:
            oracle = Web3.to_checksum_address(decoded[0])
        if question_id is None:
            question_id = '0x' + decoded[1].hex()
        if outcome_slot_count is None:
            outcome_slot_count = int(decoded[2])
        if condition_id is None:
            condition_id = '0x' + decoded[3].hex()
    elif len(data_bytes) > 0:
        # 兜底尝试：仅按 outcomeSlotCount 解码
        try:
            outcome_slot_count = int(abi_decode(['uint256'], data_bytes)[0])
        except Exception as exc:
            raise ValueError(f"Unable to decode ConditionPreparation data: {exc}") from exc

    # 必要字段校验与补全
    if oracle is None or question_id is None:
        raise ValueError("Missing oracle or questionId in ConditionPreparation log")
    if outcome_slot_count is None:
        # 二元市场默认2，但仍尽量从日志获取；这里保守设为2
        outcome_slot_count = 2
    if condition_id is None:
        condition_id = compute_condition_id(oracle, question_id, outcome_slot_count)

    # 计算 YES/NO TokenId（输出为十进制字符串）
    positions = derive_binary_positions(
        oracle=oracle,
        question_id=question_id,
        collateral_token=USDC_ADDRESS,
        condition_id=condition_id
    )
    yes_token_id = token_id_to_decimal(positions.position_yes)
    no_token_id = token_id_to_decimal(positions.position_no)

    return {
        "conditionId": condition_id,
        "oracle": oracle,
        "questionId": question_id,
        "outcomeSlotCount": outcome_slot_count,
        "collateralToken": USDC_ADDRESS,
        "yesTokenId": yes_token_id,
        "noTokenId": no_token_id
    }


def main():
    """命令行入口"""
    parser = argparse.ArgumentParser(description='Decode Polymarket market parameters')
    parser.add_argument('--market-slug', help='Market slug from Gamma API')
    parser.add_argument('--tx-hash', help='Transaction hash containing ConditionPreparation event')
    parser.add_argument('--log-index', type=int, help='Log index in transaction')
    parser.add_argument('--output', help='Output JSON file path (optional)')

    args = parser.parse_args()

    try:
        # 根据输入参数选择解码方式
        if args.market_slug:
            result = decode_market_from_gamma(args.market_slug)
        elif args.tx_hash and args.log_index is not None:
            result = decode_market_from_log(args.tx_hash, args.log_index)
        else:
            parser.error("Must provide either --market-slug or (--tx-hash and --log-index)")

        # 输出结果
        if args.output:
            with open(args.output, 'w') as f:
                json.dump(result, f, indent=2)
            print(f"Market data saved to {args.output}")
        else:
            print(json.dumps(result, indent=2))

    except Exception as e:
        print(f"Error: {e}")
        raise


if __name__ == "__main__":
    main()
