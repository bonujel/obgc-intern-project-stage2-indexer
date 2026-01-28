"""
Demo入口
提供命令行接口用于验收测试
"""
import argparse
import json
import logging
import sys
from pathlib import Path

from .config.settings import DB_PATH
from .db.schema import init_db
from .indexer.run import run_indexer, get_block_from_tx

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def format_output(result: dict, market_slug: str = None, db_path: str = None) -> dict:
    """
    格式化输出以符合验收标准

    Args:
        result: 索引器运行结果
        market_slug: 市场slug
        db_path: 数据库路径

    Returns:
        格式化的输出字典
    """
    trades_result = result.get('trades_indexing', {})

    # 格式化sample_trades
    sample_trades = []
    for trade in trades_result.get('sample_trades', [])[:5]:
        sample_trades.append({
            'tx_hash': trade['tx_hash'],
            'log_index': trade['log_index'],
            'block_number': trade['block_number'],
            'timestamp': trade['timestamp'].isoformat() if trade.get('timestamp') else None,
            'side': trade['side'],
            'outcome': trade['outcome'],
            'price': trade['price'],
            'size': trade['size'],
            'token_id': trade['token_id']
        })

    # 获取market_id
    market_id = None
    if trades_result.get('sample_trades'):
        market_id = trades_result['sample_trades'][0].get('market_id')

    output = {
        'stage2': {
            'from_block': trades_result.get('from_block'),
            'to_block': trades_result.get('to_block'),
            'inserted_trades': trades_result.get('inserted_trades', 0),
            'market_slug': market_slug,
            'market_id': market_id,
            'sample_trades': sample_trades,
            'db_path': db_path
        }
    }

    return output


def main():
    """命令行入口"""
    parser = argparse.ArgumentParser(
        description='Polymarket Indexer Demo',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    # 输入参数
    parser.add_argument(
        '--tx-hash',
        help='Transaction hash to index'
    )
    parser.add_argument(
        '--from-block',
        type=int,
        help='Start block number'
    )
    parser.add_argument(
        '--to-block',
        type=int,
        help='End block number'
    )
    parser.add_argument(
        '--event-slug',
        help='Event slug for market discovery'
    )
    parser.add_argument(
        '--market-slug',
        help='Market slug for single market discovery'
    )

    # 数据库参数
    parser.add_argument(
        '--db',
        default=DB_PATH,
        help=f'Database path (default: {DB_PATH})'
    )
    parser.add_argument(
        '--reset-db',
        action='store_true',
        help='Reset database before running'
    )

    # 输出参数
    parser.add_argument(
        '--output',
        help='Output JSON file path'
    )

    args = parser.parse_args()

    try:
        # 初始化数据库
        logger.info(f"Initializing database: {args.db}")
        conn = init_db(args.db, reset=args.reset_db)

        # 确定区块范围
        from_block = args.from_block
        to_block = args.to_block

        # 如果提供了tx_hash但没有区块范围，从交易获取区块号
        if args.tx_hash and (from_block is None or to_block is None):
            block_number = get_block_from_tx(args.tx_hash)
            from_block = block_number
            to_block = block_number
            logger.info(f"Transaction is in block {block_number}")

        # 运行索引器
        logger.info("Running indexer...")
        result = run_indexer(
            conn=conn,
            from_block=from_block,
            to_block=to_block,
            tx_hash=args.tx_hash,
            event_slug=args.event_slug,
            market_slug=args.market_slug
        )

        # 格式化输出
        output = format_output(
            result,
            market_slug=args.event_slug or args.market_slug,
            db_path=args.db
        )

        # 输出结果
        if args.output:
            output_path = Path(args.output)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, 'w') as f:
                json.dump(output, f, indent=2)
            logger.info(f"Output saved to {args.output}")
            print(f"Output saved to {args.output}")
        else:
            print(json.dumps(output, indent=2))

        # 关闭数据库连接
        conn.close()

        logger.info("Indexer completed successfully")
        return 0

    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
        print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
