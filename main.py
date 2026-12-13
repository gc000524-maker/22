import ccxt
import pandas as pd
import pandas_ta as ta
import requests
import time
from datetime import datetime

# ================== 配置区 ==================
DISCORD_WEBHOOK = "https://discord.com/api/webhooks/https://discord.com/api/webhooks/1581663795967697038/xVUYiqpRHgdfbPtQsmBsTvt6sA6xfvEMvl-NNphEtlFeDRuBt44J72dSdob2B0fYYysM "  # ← 改这里

# 周期映射：代码 -> 中文显示
TIMEFRAME_MAP = {
    "5m": "5分钟",
    "15m": "15分钟",
    "30m": "30分钟",
    "1h": "1小时",
    "4h": "4小时",
    "1d": "日线",
    "1w": "周线",
    "1M": "月线",
}

TIMEFRAMES = list(TIMEFRAME_MAP.keys())

LOOKBACK = 100
SCAN_INTERVAL = 90
MIN_VOLUME_USDT = 300000

ST_LENGTH = 10
ST_MULTIPLIER = 3

PROXY = "http://uzdohxgn:6kxh4abhvzi0@45.38.107.97:6014"  # ← 改成你的代理
# ============================================

exchange = ccxt.binance({
    'enableRateLimit': True,
    'options': {'defaultType': 'future'},
    'proxies': {
        'http': PROXY,
        'https': PROXY,
    }
})

def send_discord(msg):
    try:
        r = requests.post(DISCORD_WEBHOOK, json={
            "content": msg,
            "username": "趋势反转监控"
        }, timeout=15)
        if r.status_code in (200, 204):
            print("推送成功")
        else:
            print(f"推送失败: {r.status_code}")
    except Exception as e:
        print("推送失败:", e)

def get_symbols():
    markets = exchange.load_markets()
    symbols = [s for s, m in markets.items()
               if m.get('quote') == 'USDT' and m.get('type') == 'swap'
               and m.get('active') and ':USDT' in s]
    print(f"共获取到 {len(symbols)} 个合约")
    return symbols

def check_supertrend_reversal(df):
    st = ta.supertrend(df['high'], df['low'], df['close'],
                       length=ST_LENGTH, multiplier=ST_MULTIPLIER)
    if st is None or len(st) < 2:
        return None
    direction_col = [c for c in st.columns if 'SUPERTd' in c][0]
    prev_dir = st[direction_col].iloc[-2]
    curr_dir = st[direction_col].iloc[-1]
    if prev_dir != curr_dir:
        if curr_dir == 1:
            return "趋势转多"
        elif curr_dir == -1:
            return "趋势转空"
    return None

def scan():
    symbols = get_symbols()
    print(f"[{datetime.now()}] 开始扫描，共 {len(symbols)} 个合约")

    for symbol in symbols:
        try:
            ticker = exchange.fetch_ticker(symbol)
            volume = ticker.get('quoteVolume') or 0
            if volume < MIN_VOLUME_USDT:
                continue

            for tf in TIMEFRAMES:
                try:
                    ohlcv = exchange.fetch_ohlcv(symbol, tf, limit=LOOKBACK)
                    if not ohlcv or len(ohlcv) < 30:
                        continue
                    df = pd.DataFrame(ohlcv, columns=['ts', 'open', 'high', 'low', 'close', 'volume'])
                    signal = check_supertrend_reversal(df)
                    if signal:
                        price = df['close'].iloc[-1]
                        tf_cn = TIMEFRAME_MAP.get(tf, tf)
                        msg = (
                            f"**{symbol}**\n"
                            f"周期: **{tf_cn}**\n"
                            f"**{signal}**\n"
                            f"价格: `{price:.4f}`\n"
                            f"24h成交额: `{volume/1e6:.1f}M`"
                        )
                        send_discord(msg)
                    time.sleep(0.1)
                except Exception as e:
                    print(f"{symbol} {tf}: {e}")
                    continue
            time.sleep(0.1)
        except Exception as e:
            print(f"{symbol}: {e}")
            time.sleep(0.3)

    print(f"[{datetime.now()}] 本轮完成\n")

if __name__ == "__main__":
    print("趋势反转监控已启动")
    print(f"监控周期: {list(TIMEFRAME_MAP.values())}")
    while True:
        try:
            scan()
        except Exception as e:
            print("异常:", e)
        time.sleep(SCAN_INTERVAL)