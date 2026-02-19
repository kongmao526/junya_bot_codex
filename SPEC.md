# Junya Trading Bot 需求规格说明书 (v2)

## 1. 项目概述

- **项目名称**: Junya Trading Bot
- **项目类型**: 加密货币永续合约交易机器人
- **核心功能**: 使用 AI 判断开仓，平仓、止盈止损
- **目标用户**: 个人投资者

## 2. 技术栈

- **语言**: Python 3.10+
- **交易所接口**: ccxt
- **AI 模型**: 
  - MiniMax OAuth (优先)
  - DeepSeek API
  - Gemini OAuth
- **Web 界面**: Streamlit
- **通知**: Telegram Bot

## 3. 功能需求

### 3.1 交易所对接

- 只支持 **Bitget** 永续合约
- 功能:
  - 获取账户余额 (USDT)
  - 获取当前持仓
  - 设置杠杆
  - 市价开仓/平仓
  - 获取 K 线数据 (1D/1H/5m)

### 3.2 交易对

- **交易品种**: ETH/USDT (当前只支持 ETH)

### 3.3 AI 决策系统

**输入数据**:
- 多周期 K 线指标 (1D, 1H, 5m)
- 技术指标: EMA, ADX, RSI, 布林带, ATR, MACD
- 当前持仓状态
- 策略风格

**输出决策**:
- 开仓: OPEN_LONG / OPEN_SHORT / WAIT
- 平仓: CLOSE / HOLD
- 市场状态: BULL / BEAR / RANGE
- 止损位 / 止盈位 (AI 自主判断)
- 决策理由 (完整记录)

**策略风格**:
1. **保守 (conservative)**: 
   - 牛市只做顺势 (做多)
   - 熊市只做顺势 (做空)
   - 震荡市高抛低吸

2. **平衡 (balanced)**: 
   - 牛市做多为主，涨到极端位置可以冒险做空
   - 熊市做空为主，跌到极端位置可以冒险做多
   - 震荡市高抛低吸

3. **激进 (aggressive)**: 
   - AI 完全拥有自主权
   - 没有规则限制
   - 赚钱就行

### 3.4 风控

- **止盈止损**: 完全由 AI 判断，程序不做固定设置
- AI 会根据行情给出:
  - 止损位 (stop loss)
  - 止盈位 (take profit)
  - 仓位建议

### 3.5 资金管理

**开仓资金 (3档)**:
| 档位 | 比例 | 说明 |
|------|------|------|
| 1 | 50% | 默认 |
| 2 | 20%-100% | 自定义，滚动条选择 |
| 3 | AI | AI 根据行情自动判断 |

**杠杆 (3档)**:
| 档位 | 倍数 | 说明 |
|------|------|------|
| 1 | 20x | 默认 |
| 2 | 5x-50x | 自定义，滚动条选择 |
| 3 | AI | AI 根据波动率自动判断 |

**决策间隔**:
- 持仓: 3 分钟检查一次
- 空仓: 5 分钟检查一次

### 3.6 Telegram Bot 控制

**命令**:
- /start - 欢迎信息
- /status - 查看状态
- /balance - 查看余额
- /positions - 查看持仓
- /start_bot - 开启机器人
- /stop_bot - 停止机器人

**设置命令**:
- /set_aggression - 设置交易风格 (保守/平衡/激进)
- /set_money - 设置开仓资金比例 (20-100% 或 auto)
- /set_leverage - 设置杠杆 (5-50x 或 auto)

**通知**:
- ✅ 每次 AI 决策都会发送到 Telegram
- 开仓通知 (含止损止盈位)
- 平仓通知 (含实际盈亏)
- 异常通知

### 3.7 Web 界面

**风格**: 浅色主题 (Light Theme)

**页面结构**:
1. 顶部状态栏
   - 账户余额
   - 当前持仓数
   - 交易次数
   - 机器人状态

2. 侧边栏控制面板
   - 机器人开关 (运行/停止)
   - 交易对选择 (ETH)
   - 开仓资金滑块 (20%-100% / 50% / AI)
   - 杠杆滑块 (5x-50x / 20x / AI)
   - AI 模型选择 (MiniMax OAuth / DeepSeek / Gemini)
   - 策略风格 (保守/平衡/激进)
   - 保存配置按钮

3. 主内容区
   - 持仓详情
   - 账户信息
   - AI 决策日志

### 3.8 数据记录

**决策日志** (JSONL 格式):
```json
{
  "ts": "2026-02-20T02:30:00",
  "kind": "entry",
  "symbol": "ETH/USDT:USDT",
  "decision": {
    "action": "OPEN_LONG",
    "regime": "BULL",
    "bias": "LONG",
    "stop_loss": "0.5%",
    "take_profit": "2%",
    "position_ratio": "50%",
    "leverage": "20x",
    "rationale": "1. 1小时趋势向上... 2. ADX=35... 3. RSI=45..."
  }
}
```

**状态文件** (JSON):
```json
{
  "is_active": true,
  "balance": 49.0,
  "positions": [],
  "aggression": "balanced",
  "money_ratio": "50%",
  "leverage": "20x",
  "ai_model": "minimax",
  "last_entry_ts": 1234567890,
  "last_exit_ts": 1234567890
}
```

## 4. 文件结构

```
Junya_trading/
├── config/
│   └── __init__.py       # 配置管理
├── bot/
│   ├── __init__.py
│   ├── exchange.py       # 交易所适配器
│   ├── indicators.py    # 技术指标计算
│   ├── ai_client.py    # AI 客户端
│   └── trader.py       # 交易逻辑
├── ui/
│   └── app.py          # Streamlit 界面
├── telegram/
│   └── bot.py          # Telegram 机器人
├── data/
│   ├── status.json      # 状态文件
│   └── decisions.jsonl  # 决策日志
├── .env                 # 环境变量
├── requirements.txt     # 依赖
└── main.py              # 入口
```

## 5. 环境变量 (.env)

```bash
# Bitget
BITGET_API_KEY=your_api_key
BITGET_SECRET=your_secret
BITGET_PASSWORD=your_password

# AI (至少选一个)
MINIMAX_API_KEY=your_key  # OAuth token
DEEPSEEK_API_KEY=your_key
GEMINI_API_KEY=your_key

# 交易配置
SYMBOLS=ETH
MONEY_RATIO=50%
LEVERAGE=20x
AI_MODEL=minimax
AGGRESSION=balanced

# Telegram
TELEGRAM_BOT_TOKEN=your_token
TELEGRAM_CHAT_ID=your_chat_id

ENV=production
```

## 6. 关键模块说明

### 6.1 bot/exchange.py

```python
class Exchange:
    def get_balance(self) -> float
    def get_positions(self, symbol: str) -> List[Position]
    def get_ohlcv(self, symbol: str, timeframe: str, limit: int) -> DataFrame
    def set_leverage(self, leverage: int, symbol: str)
    def create_order(self, symbol: str, side: str, amount: float) -> Order
    def close_position(self, symbol: str, side: str, amount: float) -> bool
```

### 6.2 bot/indicators.py

```python
def compute_indicators(df: DataFrame) -> Dict:
    # 返回最后一根K线的指标
    return {
        "price": float,
        "ema9": float, "ema20": float, "ema55": float,
        "adx": float, "adx_pos": float, "adx_neg": float,
        "rsi": float,
        "bb_upper": float, "bb_lower": float, "pct_b": float,
        "atr": float,
        "trend": "BULL/BEAR/RANGE"
    }
```

### 6.3 bot/ai_client.py

```python
class AIDecision:
    def get_entry_decision(self, symbol, ind_1d, ind_1h, ind_5m, current_pos, aggression) -> Dict:
        # 返回开仓决策
        return {
            "action": "OPEN_LONG/OPEN_SHORT/WAIT",
            "regime": "BULL/BEAR/RANGE",
            "stop_loss": "0.5%",  # AI判断的止损位
            "take_profit": "2%",   # AI判断的止盈位
            "position_ratio": "50%",  # AI判断的仓位
            "leverage": "20x",  # AI判断的杠杆
            "rationale": "1... 2... 3..."
        }
    
    def get_exit_decision(self, symbol, ind_1h, ind_5m, current_pos) -> Dict:
        # 返回平仓决策
        return {
            "action": "CLOSE/HOLD",
            "rationale": "1... 2... 3..."
        }
```

### 6.4 bot/trader.py

```python
class Trader:
    def run_cycle(self):
        # 主循环
        1. 获取余额
        2. 遍历交易对
        3. 有持仓 -> 检查是否平仓
        4. 无持仓 -> 检查是否开仓
        5. 记录决策
        6. 发送 Telegram 通知 (每次决策都发!)
```

### 6.5 telegram/bot.py

```python
# 命令处理器
- /start - 欢迎
- /status - 状态
- /balance - 余额
- /positions - 持仓
- /start_bot - 开启
- /stop_bot - 停止
- /set_aggression [保守/平衡/激进]
- /set_money [20-100] 或 [auto]
- /set_leverage [5-50] 或 [auto]
```

### 6.6 ui/app.py

- 浅色主题 (Light Theme)
- 侧边栏控制
- 滑块选择资金/杠杆

## 7. 部署说明

```bash
# 1. 克隆项目
git clone https://github.com/kongmao526/Junya_trading.git
cd Junya_trading

# 2. 创建虚拟环境
python -m venv venv
source venv/bin/activate

# 3. 安装依赖
pip install -r requirements.txt

# 4. 配置
cp .env.example .env
# 编辑 .env

# 5. 运行
python main.py --mode trade
streamlit run ui/app.py
python -m telegram.bot
```

---

**文档版本**: v2.0
**最后更新**: 2026-02-20
