import os
import time
from datetime import datetime

import ccxt
import pandas as pd
import pandas_ta as ta
import requests


DISCORD_WEBHOOK = os.environ.get("DISCORD_WEBHOOK")

TIMEFRAME = "5m"
LOOKBACK = 100
SCAN_INTERVAL = 90
MIN_VOLUME_USDT = 800_000
ONLY_LONG = True
ST_LENGTH = 10
ST_MULTIPLIER = 3

exchange = ccxt.binance({
    "enableRateLimit": True,
    "options": {"defaultType": "future"},
})


def send_discord(msg):
    if not DISCORD_WEBHOOK:
        raise RuntimeError("请先设置 DISCORD_WEBHOOK 环境变量")

    response = requests.post(
        DISCORD_WEBHOOK,
        json={"content": msg, "username": "Supertrend监控"},
        timeout=15,
    )
    response.raise_for_status()


def get_symbols():
    markets = exchange.load_markets()
    return [
        symbol
        for symbol, market in markets.items()
        if market.get("quote") == "USDT"
        and market.get("type") == "swap"
        and market.get("active")
        and ":USDT" in symbol
    ]


def check_supertrend_flip(df):
    supertrend = ta.supertrend(
        df["high"],
        df["low"],
        df["close"],
        length=ST_LENGTH,
        multiplier=ST_MULTIPLIER,
    )
    if supertrend is None or len(supertrend) < 2:
        return None

    direction_columns = [column for column in supertrend.columns if "SUPERTd" in column]
    if not direction_columns:
        return None

    direction = supertrend[direction_columns[0]]
    previous_direction = direction.iloc[-2]
    current_direction = direction.iloc[-1]
    if pd.notna(previous_direction) and pd.notna(current_direction):
        if previous_direction != current_direction and current_direction == 1:
            return "多头"
    return None


def scan():
    symbols = get_symbols()
    print(f"[{datetime.now()}] 扫描 {len(symbols)} 个合约")

    for symbol in symbols:
        try:
            ticker = exchange.fetch_ticker(symbol)
            if (ticker.get("quoteVolume") or 0) < MIN_VOLUME_USDT:
                continue

            ohlcv = exchange.fetch_ohlcv(symbol, TIMEFRAME, limit=LOOKBACK)
            df = pd.DataFrame(
                ohlcv,
                columns=["ts", "open", "high", "low", "close", "volume"],
            )
            signal = check_supertrend_flip(df)
            if signal:
                price = df["close"].iloc[-1]
                message = (
                    f"**{symbol}** {TIMEFRAME} Supertrend 翻转为 {signal} "
                    f"| 价格: `{price:.4f}`"
                )
                send_discord(message)

            time.sleep(0.25)
        except Exception as error:
            print(symbol, error)
            time.sleep(1)


def main():
    if not DISCORD_WEBHOOK:
        raise RuntimeError("请先设置 DISCORD_WEBHOOK 环境变量")

    print("自动化监控已启动")
    while True:
        try:
            scan()
        except Exception as error:
            print("异常:", error)
        time.sleep(SCAN_INTERVAL)


if __name__ == "__main__":
    main()
