from __future__ import annotations

import json

from ai_trading_team.web import analyze

# 瀏覽器內沒有網路出口（且 Yahoo 不允許跨網域讀取），離線版固定使用模擬盤。
OFFLINE_MODE = "mock"


def analyze_json(ticker: str) -> str:
    status, body = analyze(ticker, OFFLINE_MODE)
    return json.dumps({"status": status, "body": body}, ensure_ascii=False)
