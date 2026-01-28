# Polymarket 链上市场与交易索引器

这是一个针对 Polymarket 市场和交易的链上数据索引器，从 Polygon 链上获取交易数据，存储到本地 SQLite 数据库，并提供 REST API 查询接口。

## 功能特性

- **任务 A：Market Discovery** - 从 Gamma API 获取市场信息并存储
- **任务 B：Trades Indexer** - 扫描区块链 OrderFilled 事件并索引交易
- **任务 C：API Server** - 提供查询市场和交易的 REST API

## 快速开始

### 1. 环境配置

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑 .env 文件，填入你的 RPC_URL
# RPC_URL=https://polygon-mainnet.g.alchemy.com/v2/YOUR_API_KEY
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 运行索引器

```bash
# 基础用法：索引单个交易
python -m src.demo \
    --tx-hash 0x916cad96dd5c219997638133512fd17fe7c1ce72b830157e4fd5323cf4f19946 \
    --event-slug will-there-be-another-us-government-shutdown-by-january-31 \
    --output ./data/demo_output.json

# 指定区块范围索引
python -m src.demo \
    --from-block 66000000 \
    --to-block 66001000 \
    --event-slug will-there-be-another-us-government-shutdown-by-january-31 \
    --db ./data/indexer.db

# 重置数据库后重新索引
python -m src.demo \
    --tx-hash 0x916cad96dd5c219997638133512fd17fe7c1ce72b830157e4fd5323cf4f19946 \
    --event-slug will-there-be-another-us-government-shutdown-by-january-31 \
    --reset-db
```

### 4. 启动 API 服务

```bash
python -m src.api.server --db ./data/demo_indexer.db --port 8000
```

### 5. 测试 API

```bash
# 获取市场信息
curl http://127.0.0.1:8000/markets/will-there-be-another-us-government-shutdown-by-january-31

# 获取市场交易记录
curl "http://127.0.0.1:8000/markets/will-there-be-another-us-government-shutdown-by-january-31/trades?limit=10"
```

## 项目结构

```
obgc-indexer/
├── .env.example              # 环境变量模板
├── requirements.txt          # Python 依赖
├── README.md                 # 项目说明
├── stage2.md                 # 需求文档
├── data/                     # 数据目录
│   ├── demo_indexer.db      # 演示数据库
│   └── demo_output.json     # 演示输出
└── src/                      # 源代码
    ├── config/              # 配置模块
    ├── db/                  # 数据库模块
    ├── decoder/             # 解码器模块
    ├── indexer/             # 索引器核心
    ├── api/                 # API 服务
    ├── utils/               # 工具函数
    └── demo.py              # 演示入口
```

## 数据库 Schema

### events 表
存储事件信息

### markets 表
存储市场信息，包含 yes_token_id 和 no_token_id

### trades 表
存储交易记录，唯一索引：(tx_hash, log_index)

### sync_state 表
存储同步状态，支持断点续传

## API 端点

| 端点 | 说明 |
|------|------|
| `GET /events/{slug}` | 获取事件详情 |
| `GET /markets/{slug}` | 获取市场详情 |
| `GET /markets/{slug}/trades` | 获取市场交易记录（分页） |
| `GET /tokens/{token_id}/trades` | 按 TokenId 获取交易记录 |

## 验证命令

详细的验证命令请参考 `stage2.md` 文档中的"验证命令规范"章节。

## 技术栈

- Python 3.8+
- Web3.py - 区块链交互
- SQLite - 数据存储
- FastAPI - API 服务
- Gamma API - 市场元数据

## 许可证

MIT
