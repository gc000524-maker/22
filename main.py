
import ccxt
import pandas as pd
import pandas_ta as ta
import requests
import time
from datetime import datetime
import os

# ================== 配置区 ==================
DISCORD_WEBHOOK = os.getenv("DISCORD_WEBHOOK", "https://discord.com/api/webhooks/1581663795967697038/xVUYiqpRHgdfbPtQsmBsTvt6sA6xfvEMvl-NNphEtlFeDRuBt44J72dSdob2B0fYYysM ")  # ← 改这里

TIMEFRAMES = ["5m", "15m", "1h", "4h", "1d", "1w", "1M"]

LOOKBACK = 100
SCAN_INTERVAL = 90
ONLY_MAJOR = False                    # False = 全合约
MIN_VOLUME_USDT = 300000              # 成交额过滤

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
        requests.post(DISCORD_WEBHOOK, json={
            "content": msg,
            "username": "Supertrend-全合约"
        }, timeout=15)
        print("推送成功")
    except Exception as e:
        print("推送失败:", e)

def get_symbols():
    """获取币安所有 USDT 永续合约"""
    if ONLY_MAJOR:
        return ["BTC/USDT:USDT", "ETH/USDT:USDT", "SOL/USDT:USDT", "BNB/USDT:USDT"]
    markets = exchange.load_markets()
    symbols = []
    for s, m in markets.items():
        if (m.get('quote') == 'USDT' and 
            m.get('type') == 'swap' and 
            m.get('active') and 
            ':USDT' in s):
            symbols.append(s)
    print(f"共获取到 {len(symbols)} 个合约")
    return symbols

def check_supertrend_flip(df):
    """检测 Supertrend 方向翻转（多头/空头都返回）"""
    st = ta.supertrend(df['high'], df['low'], df['close'],
                       length=ST_LENGTH, multiplier=ST_MULTIPLIER)
    if st is None or len(st) < 2:
        return None
    direction_col = [c for c in st.columns if 'SUPERTd' in c][0]
    prev_dir = st[direction_col].iloc[-2]
    curr_dir = st[direction_col].iloc[-1]
    
    if prev_dir != curr_dir:
        if curr_dir == 1:
            return "多头"
        elif curr_dir == -1:
            return "空头"
    return None

def scan():
    symbols = get_symbols()
    print(f"[{datetime.now()}] 开始全合约 Supertrend 扫描（多空都推），共 {len(symbols)} 个")

    for symbol in symbols:
        try:
            ticker = exchange.fetch_ticker(symbol)
            volume = ticker.get('quoteVolume') or 0
            if volume < MIN_VOLUME_USDT:
                continue

            for tf in TIMEFRAMES:
                try:
                    ohlcv = exchange.fetch_ohlcv(symbol, tf, limit=LOOKBACK)
                    if not ohlcv or len(ohlcv) < ST_LENGTH + 5:
                        continue
                    df = pd.DataFrame(ohlcv, columns=['ts', 'open', 'high', 'low', 'close', 'volume'])
                    signal = check_supertrend_flip(df)
                    if signal:
                        price = df['close'].iloc[-1]
                        msg = (
                            f"**{symbol}**\n"
                            f"周期: **{tf}**\n"
                            f"Supertrend 翻转为 **{signal}**\n"
                            f"价格: `{price:.4f}`\n"
                            f"24h成交额: `{volume/1e6:.1f}M`"
                        )
                        send_discord(msg)
                    time.sleep(0.12)
                except Exception as e:
                    print(f"{symbol} {tf}: {e}")
                    continue
            time.sleep(0.15)
        except Exception as e:
            print(f"{symbol}: {e}")
            time.sleep(0.4)

    print(f"[{datetime.now()}] 本轮扫描完成\n")

if name == "__main__":
    print("全合约多周期 Supertrend 监控已启动（多头+空头）")
    print(f"监控周期: {TIMEFRAMES}")
    while True:
        try:
            scan()
        except Exception as e:
            print("异常:", e)
        time.sleep(SCAN_INTERVAL)