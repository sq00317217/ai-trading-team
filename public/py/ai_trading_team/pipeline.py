from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from ai_trading_team.agents.butcher import analyze as butcher_analyze
from ai_trading_team.agents.debate import analyze as debate_analyze
from ai_trading_team.agents.lonewolf import analyze as lonewolf_analyze
from ai_trading_team.agents.risk_guard import apply_risk_guard
from ai_trading_team.agents.zhuge import analyze as zhuge_analyze
from ai_trading_team.classify import signed
from ai_trading_team.data.collector import collect
from ai_trading_team.models import Report
from ai_trading_team.report import build_report

log = logging.getLogger("desk")
# 香港沒有夏令時，固定 UTC+8 結果相同，且不需要系統時區資料庫（瀏覽器內的 Pyodide 沒有）。
HKT = timezone(timedelta(hours=8), "HKT")


def _capture(logs: list[str]) -> logging.Handler:
    handler = logging.Handler()

    def emit(record: logging.LogRecord) -> None:
        logs.append(handler.format(record))

    handler.emit = emit  # type: ignore[method-assign]
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%H:%M:%S"))
    return handler


def run(ticker: str, mode: str = "live") -> Report:
    logs: list[str] = []
    handler = _capture(logs)
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    try:
        log.info("開始 %s mode=%s", ticker.upper(), mode)
        bundle = collect(ticker, mode)
        log.info(
            "資料完整度 %.0f%% 缺少 %s",
            bundle.completeness * 100,
            "、".join(bundle.missing) or "無",
        )
        zhuge = zhuge_analyze(bundle)
        log.info("諸葛 %s %s", signed(zhuge.score), zhuge.regime)
        butcher = butcher_analyze(bundle)
        log.info("屠夫 %s %s 可信度%s", signed(butcher.score), butcher.phase, butcher.credibility)
        raw = lonewolf_analyze(bundle, zhuge, butcher)
        log.info("獨狼 原始方向 %s 綜合 %.0f", raw.action, raw.composite)
        debate = debate_analyze(bundle, zhuge, butcher, raw)
        log.info("仲裁 置信 %s%%", debate.confidence)
        final, gates = apply_risk_guard(raw, debate, bundle)
        log.info("風控 最終 %s 倉位 %.1f%%", final.action, final.position_pct)
        analyzed_at = datetime.now(HKT).strftime("%Y-%m-%d %H:%M HKT")
        return build_report(
            analyzed_at=analyzed_at,
            bundle=bundle,
            zhuge=zhuge,
            butcher=butcher,
            raw=raw,
            final=final,
            debate=debate,
            gates=gates,
            logs=list(logs),
        )
    finally:
        log.removeHandler(handler)
