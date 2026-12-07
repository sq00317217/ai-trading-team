from __future__ import annotations

import json
import logging
import re
import urllib.parse
import urllib.request
from collections.abc import Callable

from ai_trading_team.models import SourceQuote

log = logging.getLogger("desk.sources")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122 Safari/537.36"
TIMEOUT = 8
GAP_WARNING_PCT = 2.0
TV_EXCHANGES = ("NASDAQ", "NYSE", "AMEX")
GOOGLE_EXCHANGES = ("NASDAQ", "NYSE", "NYSEARCA", "NYSEAMERICAN")
_GOOGLE_PRICE = re.compile(r'data-last-price="([0-9.]+)"')
_GOOGLE_CURRENCY = re.compile(r'data-currency-code="([A-Z]{3})"')
_GOOGLE_TITLE = re.compile(r"<title>(.*?) \\([^)]*\\) Stock Price")
_GOOGLE_HEADLINE = re.compile(r'jsname="Pdsbrc"[^>]*><span>([^0-9<]*)([0-9][0-9,]*(?:\\.[0-9]+)?)</span>')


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


def tradingview(symbol: str) -> SourceQuote:
    tickers = [f"{exchange}:{symbol}" for exchange in TV_EXCHANGES]
    payload = json.dumps({"symbols": {"tickers": tickers}, "columns": ["close", "RSI", "SMA20", "SMA200", "ATR", "Recommend.All"]}).encode()
    raw = _fetch("https://scanner.tradingview.com/america/scan", data=payload, content_type="application/json")
    rows = json.loads(raw).get("data") or []
    if not rows:
        raise SourceUnavailable("TradingView 找不到這個代碼。")
    full_symbol = rows[0]["s"]
    values = [_num(v) for v in rows[0]["d"]]
    close, rsi, sma20, sma200, atr, rating = values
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
    return SourceQuote("TradingView", "ok", close, None, " · ".join(parts), f"https://www.tradingview.com/symbols/{exchange}-{code}/")


def _num(value: object) -> float | None:
    return float(value) if isinstance(value, (int, float)) else None


def _google_price(html: str) -> float | None:
    match = _GOOGLE_PRICE.search(html)
    if match:
        currency = _GOOGLE_CURRENCY.search(html)
        code = currency.group(1) if currency else "USD"
        if code != "USD":
            raise SourceUnavailable(f"Google Finance 報價幣別是 {code}，無法直接比較。")
        return float(match.group(1))
    title = _GOOGLE_TITLE.search(html)
    start = 0
    if title:
        start = max(html.find(f">{title.group(1)}<"), 0)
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
        if price is not None:
            return SourceQuote("Google Finance", "ok", price, None, f"交易所 {exchange}（網頁報價，可能延遲）", url)
    raise SourceUnavailable("Google Finance 找不到這個代碼。")


SOURCES: tuple[tuple[str, Callable[[str], SourceQuote], Callable[[str], str]], ...] = (
    ("TradingView", tradingview, lambda s: f"https://www.tradingview.com/symbols/{s}/"),
    ("Google Finance", google_finance, lambda s: f"https://www.google.com/finance/quote/{urllib.parse.quote(s)}:NASDAQ"),
)


def with_gap(quote: SourceQuote, reference: float | None) -> SourceQuote:
    if quote.price is not None and reference:
        quote.gap_pct = (quote.price - reference) / reference * 100
    return quote


def _one(name: str, fetch: Callable[[str], SourceQuote], link: Callable[[str], str], symbol: str) -> SourceQuote:
    try:
        return fetch(symbol)
    except SourceUnavailable as exc:
        return SourceQuote(name, "unavailable", None, None, str(exc), link(symbol))
    except Exception as exc:
        log.warning("%s 核對失敗：%s", name, exc)
        return SourceQuote(name, "unavailable", None, None, "暫時連不上這個來源。", link(symbol))


def cross_check(symbol: str, reference: float | None) -> list[SourceQuote]:
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=len(SOURCES)) as pool:
        futures = [pool.submit(_one, name, fetch, link, symbol) for name, fetch, link in SOURCES]
        quotes = [future.result() for future in futures]
    return [with_gap(quote, reference) for quote in quotes]


def gap_warnings(quotes: list[SourceQuote]) -> list[str]:
    return [
        f"{quote.name} 報價 {quote.price:.2f} 與主來源相差 {quote.gap_pct:+.1f}%。"
        for quote in quotes
        if quote.status == "ok" and quote.price is not None and quote.gap_pct is not None
        and abs(quote.gap_pct) > GAP_WARNING_PCT
    ]
