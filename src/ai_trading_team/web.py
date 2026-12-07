from __future__ import annotations

import logging
import re
import threading
from dataclasses import asdict
from typing import Any
from urllib.parse import parse_qs, urlsplit

from ai_trading_team.pipeline import run

log = logging.getLogger("desk.web")

ANALYZE_PATH = "/api/analyze"
MODES = ("live", "mock")
_TICKER = re.compile(r"[A-Z]{1,5}(?:[.-][A-Z]{1,2})?")
# pipeline 用行程內共用的 logger 收集會議紀錄，併發執行會把紀錄串到別的請求。
_pipeline_lock = threading.Lock()


class RequestError(ValueError):
    """輸入不合法，回 400。"""


def parse_request(ticker: str | None, mode: str | None) -> tuple[str, str]:
    symbol = (ticker or "").strip().upper()
    if not _TICKER.fullmatch(symbol):
        raise RequestError("代碼格式不對，請輸入 1–5 個英文字母，例如 NVDA 或 BRK.B。")
    chosen = (mode or "live").strip().lower()
    if chosen not in MODES:
        raise RequestError("資料來源只能是 live 或 mock。")
    return symbol, chosen


def analyze(ticker: str | None, mode: str | None) -> tuple[int, dict[str, Any]]:
    try:
        symbol, chosen = parse_request(ticker, mode)
    except RequestError as exc:
        return 400, {"error": str(exc)}
    try:
        with _pipeline_lock:
            report = run(symbol, chosen)
    except Exception:
        log.exception("分析失敗 %s %s", symbol, chosen)
        return 500, {"error": "分析失敗，請稍後再試。"}
    return 200, asdict(report)


def analyze_url(raw_path: str) -> tuple[int, dict[str, Any]]:
    query = parse_qs(urlsplit(raw_path).query)
    return analyze(_first(query, "ticker"), _first(query, "mode"))


def _first(query: dict[str, list[str]], key: str) -> str | None:
    values = query.get(key)
    return values[0] if values else None
