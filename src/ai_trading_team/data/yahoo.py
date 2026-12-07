from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from http.cookiejar import CookieJar

from ai_trading_team.classify import fallback_name, sector_of, yield_pct
from ai_trading_team.indicators import compute_indicators
from ai_trading_team.models import (
    Bar,
    Bundle,
    MacroSnap,
    NewsItem,
    OptionsSnap,
    UnusualOption,
)
from ai_trading_team.sentiment import credibility_of, score_headline

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)


class YahooError(RuntimeError):
    pass


def _opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))


def _read(opener: urllib.request.OpenerDirector, url: str, accept: str = "*/*") -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    with opener.open(req, timeout=12) as res:
        return res.read()


def _json(opener: urllib.request.OpenerDirector, url: str) -> dict:
    raw = _read(opener, url, "application/json")
    return json.loads(raw.decode())


def _crumb(opener: urllib.request.OpenerDirector) -> str:
    try:
        _read(opener, "https://fc.yahoo.com")
    except urllib.error.HTTPError:
        pass
    raw = _read(opener, "https://query1.finance.yahoo.com/v1/test/getcrumb")
    crumb = raw.decode().strip()
    if not crumb or crumb.startswith("<"):
        raise YahooError("無法取得 Yahoo crumb")
    return crumb


def _chart(opener: urllib.request.OpenerDirector, symbol: str, range_: str = "1y") -> dict:
    q = urllib.parse.urlencode({"interval": "1d", "range": range_})
    encoded = urllib.parse.quote(symbol, safe="")
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}?{q}"
    data = _json(opener, url)
    result = (data.get("chart") or {}).get("result") or []
    if not result:
        err = (data.get("chart") or {}).get("error") or {}
        raise YahooError(err.get("description") or f"無 {symbol} 日線")
    return result[0]


def _bars_from_chart(result: dict) -> list[Bar]:
    timestamps = result.get("timestamp") or []
    quote = ((result.get("indicators") or {}).get("quote") or [{}])[0]
    opens = quote.get("open") or []
    highs = quote.get("high") or []
    lows = quote.get("low") or []
    closes = quote.get("close") or []
    volumes = quote.get("volume") or []
    bars: list[Bar] = []
    for i, ts in enumerate(timestamps):
        close = closes[i] if i < len(closes) else None
        if close is None:
            continue
        open_ = opens[i] if i < len(opens) and opens[i] is not None else close
        high = highs[i] if i < len(highs) and highs[i] is not None else max(open_, close)
        low = lows[i] if i < len(lows) and lows[i] is not None else min(open_, close)
        volume = volumes[i] if i < len(volumes) and volumes[i] is not None else 0
        date = datetime.fromtimestamp(ts, timezone.utc).date().isoformat()
        bars.append(Bar(date, float(open_), float(high), float(low), float(close), float(volume)))
    return bars


def _last_price(symbol: str, opener: urllib.request.OpenerDirector) -> float | None:
    try:
        result = _chart(opener, symbol, "5d")
    except YahooError:
        return None
    raw = (result.get("meta") or {}).get("regularMarketPrice")
    if raw is None:
        return None
    value = float(raw)
    if symbol in {"^TNX", "^IRX", "^FVX"}:
        return yield_pct(value)
    return value


def _fed_view(bill: float | None, us10y: float | None) -> str:
    if bill is None or us10y is None:
        return "未知（短債或十年期缺資料，不作利率路徑判斷）"
    if bill >= 4.75 and us10y >= 4.6:
        return "鷹派（短債利率仍高，市場沒有計入明顯寬鬆）"
    if bill <= 3.6:
        return "鴿派（短債已反映降息）"
    return "中性（短債與十年期都未走出單邊寬鬆）"


def _news(opener: urllib.request.OpenerDirector, ticker: str) -> list[NewsItem]:
    q = urllib.parse.urlencode(
        {"q": ticker, "quotesCount": 0, "newsCount": 6, "enableFuzzyQuery": "false"}
    )
    url = f"https://query1.finance.yahoo.com/v1/finance/search?{q}"
    try:
        data = _json(opener, url)
    except Exception:
        return []
    items: list[NewsItem] = []
    for row in data.get("news") or []:
        title = (row.get("title") or "").strip()
        if not title:
            continue
        source = row.get("publisher") or "未知來源"
        items.append(NewsItem(title, source, score_headline(title), credibility_of(source)))
    return items


def _unusual(rows: list[dict], side: str, use_oi: bool) -> list[UnusualOption]:
    found: list[UnusualOption] = []
    volumes = [float(row.get("volume") or 0) for row in rows]
    if not volumes:
        return found
    volumes_sorted = sorted(volumes)
    median = volumes_sorted[len(volumes_sorted) // 2]
    for row in rows:
        volume = float(row.get("volume") or 0)
        oi_raw = row.get("openInterest")
        oi = float(oi_raw) if oi_raw is not None else 0.0
        strike = float(row.get("strike") or 0)
        if use_oi and oi > 0 and volume >= 500 and volume > oi * 0.5:
            found.append(
                UnusualOption(side, strike, volume, oi, f"成交約為未平倉 {volume / oi:.1f} 倍")
            )
        elif not use_oi and volume >= 2000 and median > 0 and volume > median * 4:
            found.append(
                UnusualOption(side, strike, volume, None, "近月成交遠高於同到期中位數")
            )
    found.sort(key=lambda item: item.volume, reverse=True)
    return found[:3]


def _options(opener: urllib.request.OpenerDirector, ticker: str, crumb: str) -> OptionsSnap:
    def load(date: int | None = None) -> dict:
        params = {"crumb": crumb}
        if date is not None:
            params["date"] = date
        q = urllib.parse.urlencode(params)
        url = f"https://query1.finance.yahoo.com/v7/finance/options/{urllib.parse.quote(ticker)}?{q}"
        data = _json(opener, url)
        result = (data.get("optionChain") or {}).get("result") or []
        if not result:
            raise YahooError("無期權鏈")
        return result[0]

    front = load()
    expiries = front.get("expirationDates") or []
    front_opt = (front.get("options") or [{}])[0]
    front_calls = front_opt.get("calls") or []
    front_puts = front_opt.get("puts") or []
    oi_calls = front_calls
    oi_puts = front_puts
    oi_note = "未平倉取自近月。"
    front_oi = sum(float(row.get("openInterest") or 0) for row in front_calls + front_puts)
    if front_oi <= 0 and len(expiries) > 1:
        # 近月（常是 0DTE）未平倉常常還沒回補，改看約一週後、且清單中段的到期。
        pick = expiries[min(4, len(expiries) - 1)]
        later = load(int(pick))
        later_opt = (later.get("options") or [{}])[0]
        oi_calls = later_opt.get("calls") or []
        oi_puts = later_opt.get("puts") or []
        when = datetime.fromtimestamp(int(pick), timezone.utc).date().isoformat()
        oi_note = f"近月未平倉為 0，未平倉改取 {when} 到期。"

    call_volume = sum(float(row.get("volume") or 0) for row in front_calls)
    put_volume = sum(float(row.get("volume") or 0) for row in front_puts)
    call_oi = sum(float(row.get("openInterest") or 0) for row in oi_calls)
    put_oi = sum(float(row.get("openInterest") or 0) for row in oi_puts)
    use_oi = call_oi + put_oi > 0
    unusual = []
    if use_oi:
        unusual = _unusual(oi_calls, "Call", True) + _unusual(oi_puts, "Put", True)
        unusual.sort(key=lambda item: item.volume, reverse=True)
    return OptionsSnap(
        call_volume=call_volume,
        put_volume=put_volume,
        call_oi=call_oi,
        put_oi=put_oi,
        put_call_volume=(put_volume / call_volume) if call_volume else None,
        put_call_oi=(put_oi / call_oi) if call_oi else None,
        unusual=unusual[:3],
        available=True,
        note=oi_note,
    )


def _finnhub_news(ticker: str) -> list[NewsItem]:
    key = os.getenv("FINNHUB_API_KEY", "").strip()
    if not key:
        return []
    end = datetime.now(timezone.utc).date()
    start = end - timedelta(days=14)
    q = urllib.parse.urlencode(
        {"symbol": ticker, "from": start.isoformat(), "to": end.isoformat(), "token": key}
    )
    url = f"https://finnhub.io/api/v1/company-news?{q}"
    try:
        with urllib.request.urlopen(
            urllib.request.Request(url, headers={"User-Agent": UA}), timeout=12
        ) as res:
            rows = json.loads(res.read().decode())
    except Exception:
        return []
    items: list[NewsItem] = []
    for row in rows[:6]:
        title = (row.get("headline") or "").strip()
        if not title:
            continue
        source = row.get("source") or "Finnhub"
        items.append(NewsItem(title, source, score_headline(title), credibility_of(source)))
    return items


def _fred_dgs10() -> float | None:
    key = os.getenv("FRED_API_KEY", "").strip()
    if not key:
        return None
    q = urllib.parse.urlencode(
        {
            "series_id": "DGS10",
            "api_key": key,
            "file_type": "json",
            "sort_order": "desc",
            "limit": 5,
        }
    )
    url = f"https://api.stlouisfed.org/fred/series/observations?{q}"
    try:
        with urllib.request.urlopen(
            urllib.request.Request(url, headers={"User-Agent": UA}), timeout=12
        ) as res:
            data = json.loads(res.read().decode())
    except Exception:
        return None
    for row in data.get("observations") or []:
        raw = row.get("value")
        if raw and raw != ".":
            return float(raw)
    return None


def _polygon_bars(ticker: str) -> list[Bar]:
    key = os.getenv("POLYGON_API_KEY", "").strip()
    if not key:
        return []
    end = datetime.now(timezone.utc).date()
    start = end - timedelta(days=420)
    q = urllib.parse.urlencode(
        {"adjusted": "true", "sort": "asc", "limit": 300, "apiKey": key}
    )
    url = (
        f"https://api.polygon.io/v2/aggs/ticker/{urllib.parse.quote(ticker)}"
        f"/range/1/day/{start.isoformat()}/{end.isoformat()}?{q}"
    )
    try:
        with urllib.request.urlopen(
            urllib.request.Request(url, headers={"User-Agent": UA}), timeout=12
        ) as res:
            data = json.loads(res.read().decode())
    except Exception:
        return []
    bars: list[Bar] = []
    for row in data.get("results") or []:
        ts = int(row.get("t") or 0) / 1000
        date = datetime.fromtimestamp(ts, timezone.utc).date().isoformat()
        bars.append(
            Bar(
                date,
                float(row["o"]),
                float(row["h"]),
                float(row["l"]),
                float(row["c"]),
                float(row.get("v") or 0),
            )
        )
    return bars


def yahoo_bundle(ticker: str) -> Bundle:
    symbol = ticker.upper()
    opener = _opener()
    result = _chart(opener, symbol, "1y")
    meta = result.get("meta") or {}
    bars = _polygon_bars(symbol) or _bars_from_chart(result)
    if len(bars) < 30:
        raise YahooError(f"{symbol} 日線不足")
    price = float(meta.get("regularMarketPrice") or bars[-1].close)
    post = meta.get("postMarketPrice")
    post_price = float(post) if isinstance(post, (int, float)) and post else None
    name = meta.get("shortName") or fallback_name(symbol)
    vix = _last_price("^VIX", opener)
    us10y = _fred_dgs10()
    if us10y is None:
        us10y = _last_price("^TNX", opener)
    bill = _last_price("^IRX", opener)
    news = _finnhub_news(symbol) or _news(opener, symbol)
    options = OptionsSnap()
    try:
        options = _options(opener, symbol, _crumb(opener))
    except Exception:
        options = OptionsSnap(available=False, note="期權鏈暫時取不到。")
    macro = MacroSnap(
        us10y=us10y,
        vix=vix,
        bill=bill,
        fed_view=_fed_view(bill, us10y),
        available=us10y is not None and vix is not None,
    )
    notes = ["行情：Yahoo 日線。"]
    if os.getenv("POLYGON_API_KEY"):
        notes.append("日線優先 Polygon。")
    if os.getenv("FRED_API_KEY"):
        notes.append("十年期優先 FRED DGS10。")
    if os.getenv("FINNHUB_API_KEY"):
        notes.append("新聞優先 Finnhub。")
    if options.note:
        notes.append(options.note)
    return Bundle(
        ticker=symbol,
        name=name,
        sector=sector_of(symbol),
        price=price,
        post_price=post_price,
        bars=bars,
        indicators=compute_indicators(bars),
        news=news,
        options=options,
        macro=macro,
        completeness=0,
        missing=[],
        source="live",
        source_note=" ".join(notes),
    )
