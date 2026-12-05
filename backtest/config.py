"""Frozen research design.

These values were chosen before any performance number was computed.
Do not edit them to improve the reported result.
"""

FAST_WINDOW = 50
SLOW_WINDOW = 200
COMMISSION_BPS = 10.0
SLIPPAGE_BPS = 5.0
INITIAL_CASH = 10_000.0

# Binance spot USDT pairs with long public histories.
# SOL is included knowing it listed later; the equal-weight book waits for it.
SYMBOLS = ("BTCUSDT", "ETHUSDT", "SOLUSDT")
ASSET_NAMES = {
    "BTCUSDT": ("比特币", "Bitcoin"),
    "ETHUSDT": ("以太坊", "Ethereum"),
    "SOLUSDT": ("索拉纳", "Solana"),
}

# First Binance spot kline day, through the last complete month before the
# build date of this report (2026-12-05). Not chosen after seeing returns.
DOWNLOAD_START = "2017-08-17"
DOWNLOAD_END = "2026-11-30"
TIMEFRAME = "1d"
TIMEZONE = "UTC"

SOURCE_PAGE = "https://data.binance.vision/"
SOURCE_DOCS = "https://github.com/binance/binance-public-data"
ARCHIVE_ROOT = "https://data.binance.vision/data/spot"


def cost_rate() -> float:
    return (COMMISSION_BPS + SLIPPAGE_BPS) / 10_000.0
