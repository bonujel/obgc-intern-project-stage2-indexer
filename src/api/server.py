"""
FastAPI应用入口
提供RESTful API服务
"""
import argparse
import logging
import os
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routes import router
from ..config import settings
from ..db.schema import init_db

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 创建FastAPI应用
app = FastAPI(
    title="Polymarket Indexer API",
    description="RESTful API for querying Polymarket events, markets, and trades",
    version="1.0.0"
)

# 配置CORS（允许跨域请求）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境应该限制具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(router)


@app.on_event("startup")
async def startup_event():
    """应用启动时初始化数据库"""
    logger.info(f"Initializing database: {settings.DB_PATH}")
    init_db(settings.DB_PATH, reset=False)
    logger.info("API server started successfully")


@app.get("/")
async def root():
    """根路径，返回API信息"""
    return {
        "name": "Polymarket Indexer API",
        "version": "1.0.0",
        "endpoints": {
            "events": "/events/{slug}",
            "event_markets": "/events/{slug}/markets",
            "markets": "/markets/{slug}",
            "market_trades": "/markets/{slug}/trades",
            "token_trades": "/tokens/{token_id}/trades"
        }
    }


@app.get("/health")
async def health_check():
    """健康检查端点"""
    return {"status": "healthy"}


def run_server(host: str = "0.0.0.0", port: int = 8000):
    """
    启动API服务器

    Args:
        host: 监听地址
        port: 监听端口
    """
    import uvicorn
    logger.info(f"Starting API server on {host}:{port}")
    uvicorn.run(app, host=host, port=port)


def _configure_db_path(db_path: str) -> None:
    """运行时覆盖数据库路径（供命令行参数使用）"""
    settings.DB_PATH = db_path
    os.environ["DB_PATH"] = db_path
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Polymarket Indexer API Server")
    parser.add_argument(
        "--db",
        default=settings.DB_PATH,
        help=f"Database path (default: {settings.DB_PATH})"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="API server port"
    )
    parser.add_argument(
        "--host",
        default="0.0.0.0",
        help="API server host"
    )
    args = parser.parse_args()

    _configure_db_path(args.db)
    run_server(host=args.host, port=args.port)
