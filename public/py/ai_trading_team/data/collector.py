from __future__ import annotations

import logging

from ai_trading_team.data.mock import mock_bundle
from ai_trading_team.data.public_sources import cross_check
from ai_trading_team.data.yahoo import YahooError, yahoo_bundle
from ai_trading_team.indicators import compute_indicators
from ai_trading_team.models import Bundle

log = logging.getLogger("desk.collector")

CHECKS = (
    "價格",
    "日線",
    "MA20",
    "MA200",
    "RSI",
    "MACD",
    "ATR",
    "新聞",
    "期權",
    "宏觀",
)


def assess(bundle: Bundle) -> Bundle:
    ind = bundle.indicators
    if ind.ma20 is None and bundle.bars:
        bundle.indicators = compute_indicators(bundle.bars)
        ind = bundle.indicators
    flags = {
        "價格": bundle.price is not None,
        "日線": len(bundle.bars) >= 60,
        "MA20": ind.ma20 is not None,
        "MA200": ind.ma200 is not None,
        "RSI": ind.rsi is not None,
        "MACD": ind.macd_hist is not None,
        "ATR": ind.atr is not None,
        "新聞": len(bundle.news) >= 2,
        "期權": bundle.options.available,
        "宏觀": bundle.macro.us10y is not None and bundle.macro.vix is not None,
    }
    missing = [name for name in CHECKS if not flags[name]]
    bundle.missing = missing
    bundle.completeness = 1 - len(missing) / len(CHECKS)
    return bundle


def collect(ticker: str, mode: str) -> Bundle:
    symbol = ticker.upper().strip()
    if mode == "mock":
        log.info("使用模擬資料 %s", symbol)
        return assess(mock_bundle(symbol))
    try:
        log.info("抓取即時資料 %s", symbol)
        bundle = assess(yahoo_bundle(symbol))
        bundle.quotes = cross_check(symbol, bundle.price)
        log.info(
            "多源核對 %s",
            "、".join(
                f"{q.name} {q.price:.2f}" if q.price is not None else f"{q.name} 不可用"
                for q in bundle.quotes
            ),
        )
        return bundle
    except (YahooError, OSError, TimeoutError, ValueError) as exc:
        log.warning("即時資料失敗，改模擬：%s", exc)
        bundle = mock_bundle(symbol)
        bundle.source = "mock"
        bundle.source_note = f"即時來源失敗（{exc}），已改用模擬盤。不可當成真實報價。"
        return assess(bundle)
