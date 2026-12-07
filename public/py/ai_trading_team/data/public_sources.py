"""公開行情來源的報價核對：TradingView、Google Finance、Stooq。

三者都沒有正式公開 API，只拿來和主來源（Yahoo）對照價格，不參與評分。
任何一個失敗都只標成不可用，不會讓分析中斷。
"""

from __future__ import annotations

import json
import logging
import re
import urllib.parse
import urllib.request
from collections.abc import Callable

from ai_trading_team.models import SourceQuote

log = logging.getLogger("desk.sources")

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
TIMEOUT = 8
GAP_WARNING_PCT = 2.0
TV_EXCHANGES = ("NASDAQ", "NYSE", "AMEX")
GOOGLE_EXCHANGES = ("NASDAQ", "NYSE", "NYSEARCA", "NYSEAMERICAN")
_GOOGLE_PRICE = re.compile(r'data-last-price="([0-9.]+)"')
_GOOGLE_CURRENCY = re.compile(r'data-currency-code="([A-Z]{3})"')
_GOOGLE_TITLE = re.compile(r"<title>(.*?) \([^)]*\) Stock Price")
_GOOGLE_HEADLINE = re.compile(r'jsname="Pdsbrc"[^>]*><span>([^0-9<]*)([0-9][0-9,]*(?:\.[0-9]+)?)</span>')


class SourceUnavailable(RuntimeError):
    pass


def _fetch(url: str, *, data: bytes | None = None, content_type: str | None = None) -> bytes:
    headers = {"User-Agent": UA, "Accept": "*/*"}
    if content_type:
        headers["Content-Type"] = content_type
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as res:
        return res.read()


def tv_rating(value: float | None) -> str:
    if value is None:
        return "無評級"
    if value >= 0.5:
        return "強力買入"
    if value >= 0.1:
        return "買入"
    if value > -0.1:
        return "中性"
    if value > -0.5:
        return "賣出"
    return "強力賣出"


def _num(value: object) -> float | None:
    return float(value) if isinstance(value, (int, float)) else None


def tradingview(symbol: str) -> SourceQuote:
    tickers = [f"{exchange}:{symbol}" for exchange in TV_EXCHANGES]
    payload = json.dumps(
        {
            "symbols": {"tickers": tickers},
            "columns": ["close", "RSI", "SMA20", "SMA200", "ATR", "Recommend.All"],
        }
    ).encode()
    raw = _fetch(
        "https://scanner.tradingview.com/america/scan",
        data=payload,
        content_type="application/json",
    )
    rows = json.loads(raw).get("data") or []
    if not rows:
        raise SourceUnavailable("TradingView 找不到這個代碼。")
    full_symbol = rows[0]["s"]
    close, rsi, sma20, sma200, atr, rating = (_num(v) for v in rows[0]["d"])
    if close is None:
        raise SourceUnavailable("TradingView 沒有回傳價格。")
    parts = [f"技術評級 {tv_rating(rating)}"]
    if rsi is not None:
        parts.append(f"RSI {rsi:.1f}")
    if sma20 is not None and sma200 is not None:
        parts.append(f"SMA20 {sma20:.2f} / SMA200 {sma200:.2f}")
    if atr is not None:
        parts.append(f"ATR {atr:.2f}")
    exchange, _, code = full_symbol.partition(":")
    return SourceQuote(
        name="TradingView",
        status="ok",
        price=close,
        detail=" · ".join(parts),
        url=f"https://www.tradingview.com/symbols/{exchange}-{code}/",
    )


def _google_price(html: str) -> float | None:
    match = _GOOGLE_PRICE.search(html)
    if match:
        currency = _GOOGLE_CURRENCY.search(html)
        code = currency.group(1) if currency else "USD"
        if code != "USD":
            raise SourceUnavailable(f"Google Finance 報價幣別是 {code}，無法直接比較。")
        return float(match.group(1))
    # Header index tickers use the same span without a currency symbol, so start
    # after the company name and skip prefix-less numbers.
    title = _GOOGLE_TITLE.search(html)
    start = 0
    if title:
        marker = html.find(f">{title.group(1)}<")
        start = max(marker, 0)
    for match in _GOOGLE_HEADLINE.finditer(html, start):
        prefix = match.group(1).strip()
        if prefix == "$":
            return float(match.group(2).replace(",", ""))
        if prefix:
            raise SourceUnavailable("Google Finance 報價不是美元，無法直接比較。")
    return None


def google_finance(symbol: str) -> SourceQuote:
    for exchange in GOOGLE_EXCHANGES:
        url = f"https://www.google.com/finance/quote/{urllib.parse.quote(symbol)}:{exchange}?hl=en"
        html = _fetch(url).decode("utf-8", "replace")
        price = _google_price(html)
        if price is None:
            continue
        return SourceQuote(
            name="Google Finance",
            status="ok",
            price=price,
            detail=f"交易所 {exchange}（網頁報價，可能延遲）",
            url=url,
        )
    raise SourceUnavailable("Google Finance 找不到這個代碼。")


def stooq(symbol: str) -> SourceQuote:
    code = f"{symbol.lower().replace('.', '-')}.us"
    url = f"https://stooq.com/q/d/l/?s={code}&i=d"
    text = _fetch(url).decode("utf-8", "replace")
    if not text.startswith("Date,"):
        if "verify your browser" in text.lower() or "<html" in text.lower():
            raise SourceUnavailable(
                "Stooq 要求瀏覽器人機驗證，程式不會自動繞過。可點連結在瀏覽器查看。"
            )
        raise SourceUnavailable("Stooq 沒有這個代碼的資料。")
    rows = [line for line in text.strip().splitlines()[1:] if line]
    if not rows:
        raise SourceUnavailable("Stooq 沒有這個代碼的資料。")
    columns = rows[-1].split(",")
    return SourceQuote(
        name="Stooq",
        status="ok",
        price=float(columns[4]),
        detail=f"日線收盤 {columns[0]}",
        url=f"https://stooq.com/q/?s={code}",
    )


SOURCES: tuple[tuple[str, Callable[[str], SourceQuote], Callable[[str], str]], ...] = (
    ("TradingView", tradingview, lambda s: f"https://www.tradingview.com/symbols/{s}/"),
    (
        "Google Finance",
        google_finance,
        lambda s: f"https://www.google.com/finance/quote/{urllib.parse.quote(s)}:NASDAQ",
    ),
    ("Stooq", stooq, lambda s: f"https://stooq.com/q/?s={s.lower().replace('.', '-')}.us"),
)


def with_gap(quote: SourceQuote, reference: float | None) -> SourceQuote:
    if quote.price is not None and reference:
        quote.gap_pct = (quote.price - reference) / reference * 100
    return quote


def _one(name: str, fetch: Callable[[str], SourceQuote], link: Callable[[str], str], symbol: str) -> SourceQuote:
    try:
        return fetch(symbol)
    except SourceUnavailable as exc:
        return SourceQuote(name=name, status="unavailable", detail=str(exc), url=link(symbol))
    except Exception as exc:  # 網路、格式變動都只記為不可用
        log.warning("%s 核對失敗：%s", name, exc)
        return SourceQuote(
            name=name, status="unavailable", detail="暫時連不上這個來源。", url=link(symbol)
        )


def cross_check(symbol: str, reference: float | None) -> list[SourceQuote]:
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=len(SOURCES)) as pool:
        futures = [pool.submit(_one, name, fetch, link, symbol) for name, fetch, link in SOURCES]
        quotes = [future.result() for future in futures]
    return [with_gap(quote, reference) for quote in quotes]


def gap_warnings(quotes: list[SourceQuote]) -> list[str]:
    return [
        f"{quote.name} 報價 {quote.price:.2f} 與主來源相差 {quote.gap_pct:+.1f}%，下單前請先核對行情。"
        for quote in quotes
        if quote.status == "ok"
        and quote.price is not None
        and quote.gap_pct is not None
        and abs(quote.gap_pct) > GAP_WARNING_PCT
    ]
