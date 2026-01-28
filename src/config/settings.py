"""
配置管理模块
加载环境变量和全局常量
"""
import os
from dotenv import load_dotenv
from pathlib import Path

# 加载环境变量
load_dotenv()

# RPC配置
RPC_URL = os.getenv("RPC_URL")
if not RPC_URL:
    raise ValueError("RPC_URL environment variable is required")

# 数据库配置
DB_PATH = os.getenv("DB_PATH", "./data/demo_indexer.db")

# Gamma API配置
GAMMA_API_URL = os.getenv("GAMMA_API_URL", "https://gamma-api.polymarket.com")

# 合约地址
EXCHANGE_ADDRESS = os.getenv(
    "EXCHANGE_ADDRESS",
    "0x4bFb41d5B3570DeFd03C39a9A4D8dE6Bd8B8982E"
)
NEG_RISK_EXCHANGE_ADDRESS = os.getenv(
    "NEG_RISK_EXCHANGE_ADDRESS",
    "0xC5d563A36AE78145C45a50134d48A1215220f80a"
)
CTF_ADDRESS = os.getenv(
    "CTF_ADDRESS",
    "0x4D97DCd97eC945f40cF65F87097ACe5EA0476045"
)
USDC_ADDRESS = os.getenv(
    "USDC_ADDRESS",
    "0x2791Bca1f2de4661ED88A30C99A7a9449Aa84174"
)

# 日志配置
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# 索引配置
START_BLOCK = int(os.getenv("START_BLOCK", "40000000"))
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "10000"))  # 每批处理的区块数
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))  # 最大重试次数
RETRY_DELAY = int(os.getenv("RETRY_DELAY", "1"))  # 重试延迟（秒）
# RPC日志查询最大区块跨度（Alchemy Free tier 通常为 10）
LOGS_MAX_RANGE = int(os.getenv("LOGS_MAX_RANGE", "10"))

# 确保数据目录存在
Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)


def validate_config():
    """验证配置是否完整"""
    if not RPC_URL:
        raise ValueError("RPC_URL is required")
    if not RPC_URL.startswith("http"):
        raise ValueError("RPC_URL must be a valid HTTP(S) URL")
    return True


# 自动验证配置
validate_config()
