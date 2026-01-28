"""
CTF (Conditional Token Framework) TokenId计算模块

根据Gnosis条件代币框架计算Position TokenId
"""

from dataclasses import dataclass
from typing import Optional
from web3 import Web3


@dataclass(frozen=True)
class BinaryPositions:
    """二元市场的YES/NO头寸"""
    condition_id: str
    collection_id_yes: str
    collection_id_no: str
    position_yes: str  # YES TokenId
    position_no: str   # NO TokenId


def compute_condition_id(
    oracle: str,
    question_id: str,
    outcome_slot_count: int = 2
) -> str:
    """
    计算conditionId

    conditionId = keccak256(oracle, questionId, outcomeSlotCount)

    Args:
        oracle: 预言机合约地址
        question_id: 问题标识符(bytes32)
        outcome_slot_count: 结果数量,二元市场为2

    Returns:
        conditionId (hex string)
    """
    # 确保地址格式正确
    oracle = Web3.to_checksum_address(oracle)

    # 确保question_id是bytes32格式
    if isinstance(question_id, str):
        if question_id.startswith('0x'):
            question_id = bytes.fromhex(question_id[2:])
        else:
            question_id = bytes.fromhex(question_id)

    # 编码参数
    encoded = Web3.solidity_keccak(
        ['address', 'bytes32', 'uint256'],
        [oracle, question_id, outcome_slot_count]
    )

    return '0x' + encoded.hex()


def compute_collection_id(
    parent_collection_id: str,
    condition_id: str,
    index_set: int
) -> str:
    """
    计算collectionId

    collectionId = keccak256(parentCollectionId, conditionId, indexSet)

    Args:
        parent_collection_id: 父集合ID,独立条件为bytes32(0)
        condition_id: 条件ID
        index_set: 索引集合,YES=1(0b01), NO=2(0b10)

    Returns:
        collectionId (hex string)
    """
    # 确保parent_collection_id是bytes32
    if isinstance(parent_collection_id, str):
        if parent_collection_id.startswith('0x'):
            parent_collection_id = bytes.fromhex(parent_collection_id[2:])
        else:
            parent_collection_id = bytes.fromhex(parent_collection_id)

    # 确保condition_id是bytes32
    if isinstance(condition_id, str):
        if condition_id.startswith('0x'):
            condition_id = bytes.fromhex(condition_id[2:])
        else:
            condition_id = bytes.fromhex(condition_id)

    # 编码参数
    encoded = Web3.solidity_keccak(
        ['bytes32', 'bytes32', 'uint256'],
        [parent_collection_id, condition_id, index_set]
    )

    return '0x' + encoded.hex()


def compute_position_id(
    collateral_token: str,
    collection_id: str
) -> str:
    """
    计算positionId (TokenId)

    positionId = keccak256(collateralToken, collectionId)

    Args:
        collateral_token: 抵押品代币地址(USDC)
        collection_id: 集合ID

    Returns:
        positionId (hex string)
    """
    # 确保地址格式正确
    collateral_token = Web3.to_checksum_address(collateral_token)

    # 确保collection_id是bytes32
    if isinstance(collection_id, str):
        if collection_id.startswith('0x'):
            collection_id = bytes.fromhex(collection_id[2:])
        else:
            collection_id = bytes.fromhex(collection_id)

    # 编码参数
    encoded = Web3.solidity_keccak(
        ['address', 'bytes32'],
        [collateral_token, collection_id]
    )

    return '0x' + encoded.hex()


def derive_binary_positions(
    oracle: str,
    question_id: str,
    collateral_token: str,
    condition_id: Optional[str] = None,
    parent_collection_id: str = "0x" + "00" * 32
) -> BinaryPositions:
    """
    计算二元市场的YES/NO头寸TokenId

    Args:
        oracle: 预言机地址
        question_id: 问题ID
        collateral_token: 抵押品代币地址(USDC)
        condition_id: 条件ID(可选,如果提供则跳过计算)
        parent_collection_id: 父集合ID,默认为0

    Returns:
        BinaryPositions对象,包含YES/NO TokenId
    """
    # 如果没有提供condition_id,则计算
    if condition_id is None:
        condition_id = compute_condition_id(oracle, question_id, 2)

    # 计算YES和NO的collection_id
    # YES: indexSet = 1 (0b01)
    collection_id_yes = compute_collection_id(
        parent_collection_id,
        condition_id,
        1
    )

    # NO: indexSet = 2 (0b10)
    collection_id_no = compute_collection_id(
        parent_collection_id,
        condition_id,
        2
    )

    # 计算YES和NO的position_id (TokenId)
    position_yes = compute_position_id(collateral_token, collection_id_yes)
    position_no = compute_position_id(collateral_token, collection_id_no)

    return BinaryPositions(
        condition_id=condition_id,
        collection_id_yes=collection_id_yes,
        collection_id_no=collection_id_no,
        position_yes=position_yes,
        position_no=position_no
    )
