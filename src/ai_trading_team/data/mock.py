from __future__ import annotations

import random
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from ai_trading_team.classify import fallback_name, sector_of
from ai_trading_team.indicators import compute_indicators
from ai_trading_team.models import Bar, Bundle, MacroSnap, NewsItem, OptionsSnap, UnusualOption
from ai_trading_team.sentiment import credibility_of, score_headline

HK = ZoneInfo("Asia/Hong_Kong")

PROFILES = {
    "NVDA": dict(start=92, end=148, noise=0.008, vol=48_000_000, vol_bias=1.22, seed=7),
    "TSLA": dict(start=260, end=248, noise=0.028, vol=95_000_000, vol_bias=1.55, seed=11),
    "AAPL": dict(start=176, end=198, noise=0.007, vol=52_000_000, vol_bias=0.86, seed=3),
    "JPM": dict(start=188, end=236, noise=0.008, vol=10_000_000, vol_bias=1.05, seed=5),
    "META": dict(start=480, end=590, noise=0.011, vol=16_000_000, vol_bias=1.1, seed=9),
    "AMD": dict(start=110, end=142, noise=0.016, vol=42_000_000, vol_bias=1.3, seed=13),
}

NEWS = {
    "NVDA": [
        ("NVIDIA data-center outlook stays firm into year-end", "Reuters"),
        ("出口管制清單再傳擴大，市場對高階晶片出貨存疑", "Bloomberg"),
        ("大型雲端廠追加加速器訂單", "CNBC"),
    ],
    "TSLA": [
        ("Tesla deliveries trail the louder whisper numbers", "Reuters"),
        ("價格戰疑慮再起，毛利率成為焦點", "The Wall Street Journal"),
        ("Robotaxi 時程仍缺監管時間表", "MarketWatch"),
    ],
    "AAPL": [
        ("Apple services mix offsets a flat hardware quarter", "Bloomberg"),
        ("庫克重申中國區需求穩定", "Reuters"),
        ("新機週期進入消化，供應鏈下單轉趨平穩", "Nikkei"),
    ],
}


def _business_days(n: int) -> list[str]:
    day = datetime.now(HK).date()
    out: list[str] = []
    while len(out) < n:
        if day.weekday() < 5:
            out.append(day.isoformat())
        day -= timedelta(days=1)
    out.reverse()
    return out


def _bars(ticker: str) -> list[Bar]:
    profile = PROFILES.get(ticker, None)
    rng = random.Random((profile or {}).get("seed", sum(ord(c) for c in ticker) + 17))
    start = profile["start"] if profile else 40 + rng.random() * 80
    end = profile["end"] if profile else start * (0.9 + rng.random() * 0.4)
    noise = profile["noise"] if profile else 0.015
    vol = profile["vol"] if profile else 8_000_000
    vol_bias = profile["vol_bias"] if profile else 1.0
    dates = _business_days(260)
    price = start
    bars: list[Bar] = []
    for i, date in enumerate(dates):
        t = i / (len(dates) - 1)
        target = start * ((end / start) ** t)
        gap = (target - price) * 0.35
        shock = rng.gauss(0, noise) * price
        close = max(1.0, price + gap + shock)
        open_ = price * (1 + rng.gauss(0, noise * 0.25))
        high = max(open_, close) * (1 + abs(rng.gauss(0, noise * 0.35)))
        low = min(open_, close) * (1 - abs(rng.gauss(0, noise * 0.35)))
        scale = vol_bias if i >= len(dates) - 6 else 1.0
        if ticker == "TSLA" and i >= len(dates) - 4:
            close *= 0.985
        volume = abs(rng.gauss(vol * scale, vol * 0.18))
        bars.append(Bar(date, open_, high, max(low, 0.5), close, volume))
        price = close
    return bars


def _news(ticker: str) -> list[NewsItem]:
    rows = NEWS.get(
        ticker,
        [
            (f"{ticker} 隨指數區間整理，缺少新的基本面催化", "Reuters"),
            (f"分析師對 {ticker} 維持中性評等", "Bloomberg"),
            (f"{ticker} 選擇權成交回到均值附近", "MarketWatch"),
        ],
    )
    items: list[NewsItem] = []
    for title, source in rows:
        items.append(
            NewsItem(title, source, score_headline(title), credibility_of(source))
        )
    return items


def _options(ticker: str, price: float) -> OptionsSnap:
    if ticker == "TSLA":
        call_v, put_v, call_oi, put_oi = 820_000, 910_000, 1_400_000, 1_620_000
        unusual = [
            UnusualOption("Put", round(price * 0.92, 1), 18400, 6200, "短線保護盤增加"),
        ]
    elif ticker == "AAPL":
        call_v, put_v, call_oi, put_oi = 410_000, 360_000, 2_200_000, 1_800_000
        unusual = []
    elif ticker == "NVDA":
        call_v, put_v, call_oi, put_oi = 690_000, 470_000, 1_850_000, 1_210_000
        unusual = [
            UnusualOption("Call", round(price * 1.05, 1), 22600, 8400, "價外買權成交偏熱"),
        ]
    else:
        call_v, put_v, call_oi, put_oi = 180_000, 160_000, 540_000, 490_000
        unusual = []
    return OptionsSnap(
        call_volume=call_v,
        put_volume=put_v,
        call_oi=call_oi,
        put_oi=put_oi,
        put_call_volume=put_v / call_v,
        put_call_oi=put_oi / call_oi,
        unusual=unusual,
        available=True,
        note="模擬期權簿，非交易所即時成交。",
    )


def mock_bundle(ticker: str) -> Bundle:
    symbol = ticker.upper()
    bars = _bars(symbol)
    price = bars[-1].close
    indicators = compute_indicators(bars)
    macro = MacroSnap(
        us10y=4.15,
        vix=15.6,
        bill=4.02,
        fed_view="中性（模擬情境：短債尚未定價大幅度寬鬆）",
        available=True,
    )
    missing: list[str] = []
    return Bundle(
        ticker=symbol,
        name=fallback_name(symbol),
        sector=sector_of(symbol),
        price=price,
        post_price=None,
        bars=bars,
        indicators=indicators,
        news=_news(symbol),
        options=_options(symbol, price),
        macro=macro,
        completeness=1.0,
        missing=missing,
        source="mock",
        source_note="模擬盤況。分數只用於流程驗收，不可當成真實報價。",
    )
