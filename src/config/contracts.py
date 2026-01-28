"""
合约配置模块
存储合约地址和ABI
"""
import json
from pathlib import Path

# 合约地址（从settings导入）
from .settings import (
    EXCHANGE_ADDRESS,
    NEG_RISK_EXCHANGE_ADDRESS,
    CTF_ADDRESS,
    USDC_ADDRESS
)

# OrderFilled事件签名
# event OrderFilled(
#     bytes32 indexed orderHash,
#     address indexed maker,
#     address indexed taker,
#     uint256 makerAssetId,
#     uint256 takerAssetId,
#     uint256 makerAmountFilled,
#     uint256 takerAmountFilled,
#     uint256 fee
# )
# 计算方式: keccak256("OrderFilled(bytes32,address,address,uint256,uint256,uint256,uint256,uint256)")
ORDER_FILLED_SIGNATURE = "0xd0a08e8c493f9c94f29311604c9de1b4e8c8d4c06bd0c789af57f2d65bfec0f6"

# 简化的Exchange合约ABI（只包含OrderFilled事件）
EXCHANGE_ABI = [
    {
        "anonymous": False,
        "inputs": [
            {"indexed": True, "name": "orderHash", "type": "bytes32"},
            {"indexed": True, "name": "maker", "type": "address"},
            {"indexed": True, "name": "taker", "type": "address"},
            {"indexed": False, "name": "makerAssetId", "type": "uint256"},
            {"indexed": False, "name": "takerAssetId", "type": "uint256"},
            {"indexed": False, "name": "makerAmountFilled", "type": "uint256"},
            {"indexed": False, "name": "takerAmountFilled", "type": "uint256"},
            {"indexed": False, "name": "fee", "type": "uint256"}
        ],
        "name": "OrderFilled",
        "type": "event"
    }
]

# CTF合约ABI（用于计算tokenId）
CTF_ABI = [
    {
        "inputs": [
            {"name": "collateralToken", "type": "address"},
            {"name": "conditionId", "type": "bytes32"},
            {"name": "indexSet", "type": "uint256"}
        ],
        "name": "getPositionId",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "pure",
        "type": "function"
    }
]


def get_exchange_addresses():
    """获取所有Exchange合约地址列表"""
    return [EXCHANGE_ADDRESS, NEG_RISK_EXCHANGE_ADDRESS]


def get_contract_abi(contract_name):
    """
    获取合约ABI

    Args:
        contract_name: 合约名称 ('exchange', 'ctf')

    Returns:
        合约ABI列表
    """
    if contract_name.lower() == 'exchange':
        return EXCHANGE_ABI
    elif contract_name.lower() == 'ctf':
        return CTF_ABI
    else:
        raise ValueError(f"Unknown contract: {contract_name}")
