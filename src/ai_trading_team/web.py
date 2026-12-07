from __future__ import annotations

import logging
import re
from dataclasses import asdict
from typing import Any
from urllib.parse import parse_qs, urlsplit

from ai_trading_team.pipeline import run

log = logging.getLogger("desk.web")
ANALYZE_PATH = "/api/analyze"
_TICKER = re.compile(r"[A-Z]{1,5}(?:[.-][A-Z]{1,2})?")


class RequestError(ValueError):
    pass


def parse_request(ticker: str | None) -> str:
    symbol = (ticker or "").strip().upper()
    if not _TICKER.fullmatch(symbol):
        raise RequestError("代碼格式不對，請輸入 1–5 個英文字母，例如 NVDA 或 BRK.B。")
    return symbol


def analyze(ticker: str | None, mode: str | None = None) -> tuple[int, dict[str, Any]]:
    try:
        symbol = parse_request(ticker)
    except RequestError as exc:
        return 400, {"error": str(exc)}
    if mode not in (None, "", "live"):
        return 400, {"error": "此版本只支援即時行情，不提供模擬盤。"}
    try:
        report = run(symbol, "live")
    except Exception:
        log.exception("分析失敗 %s", symbol)
        return 500, {"error": "即時資料抓取或分析失敗，請稍後再試。"}
    return 200, asdict(report)


def analyze_url(raw_path: str) -> tuple[int, dict[str, Any]]:
    query = parse_qs(urlsplit(raw_path).query)
    values = query.get("ticker")
    modes = query.get("mode")
    ticker = values[0] if values else None
    mode = modes[0] if modes else None
    return analyze(ticker, mode)
