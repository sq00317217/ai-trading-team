from __future__ import annotations

from ai_trading_team.classify import px, signed
from ai_trading_team.data.public_sources import gap_warnings
from ai_trading_team.models import Bundle, ButcherView, DebateView, Gate, Plan, Report, ZhugeView

SOURCE_LABEL = {"live": "即時行情", "mock": "模擬盤"}


def _entry(action: str, plan: Plan) -> str:
    if action == "減倉":
        return "不加倉"
    if action != "買入" or plan.entry_low is None or plan.entry_high is None:
        return "不適用"
    return f"{plan.entry_low:.2f} – {plan.entry_high:.2f}"


def _stop(action: str, plan: Plan) -> str:
    if action not in {"買入", "減倉"} or plan.stop is None or plan.stop_pct is None:
        return "不適用"
    return f"{plan.stop:.2f}（-{plan.stop_pct * 100:.1f}%）"


def _targets(action: str, plan: Plan) -> str:
    if action != "買入" or plan.target1 is None or plan.target2 is None:
        return "不適用"
    return f"第一目標 {plan.target1:.2f}；第二目標 {plan.target2:.2f}"


def _position(action: str, plan: Plan) -> str:
    if action == "減倉":
        return f"減至 {plan.position_pct:.1f}% 以內"
    if action == "買入":
        return f"{plan.position_pct:.1f}%"
    return "0%"


def _risks(bundle: Bundle, plan: Plan, action: str) -> list[str]:
    risks: list[str] = []
    ind = bundle.indicators
    if bundle.price and ind.atr:
        risks.append(f"ATR 約 {ind.atr / bundle.price * 100:.1f}%，一日波動就可能打到緊止損。")
    if bundle.macro.vix is not None and bundle.macro.vix >= 20:
        risks.append(f"VIX {bundle.macro.vix:.1f}，指數層的跳動會蓋過個股形態。")
    if bundle.macro.us10y is not None and bundle.sector == "科技" and bundle.macro.us10y >= 4.5:
        risks.append(f"十年期殖利率 {bundle.macro.us10y:.2f}%，科技股的估值對利率很敏感。")
    if bundle.options.put_call_volume is not None and bundle.options.put_call_volume < 0.55:
        risks.append("買權過熱時，利多落地容易變成賣事實。")
    if plan.rationale.startswith("現價離"):
        risks.append("現價偏離短均線，直接追的回撤會先於趨勢。")
    if bundle.source == "mock":
        risks.append(bundle.source_note)
    if bundle.missing:
        risks.append("缺：" + "、".join(bundle.missing) + "。")
    if action.startswith("資料不足"):
        risks.append("資料缺口超過 30%，這次沒有交易計畫。")
    if not risks:
        risks.append("主要風險是計畫失效：收盤跌破止損就離場，不攤平。")
    return risks


def _quotes_md(report: Report) -> list[str]:
    if not report.quotes:
        return []
    lines = ["## 多源報價核對", ""]
    for quote in report.quotes:
        if quote.status == "ok" and quote.price is not None:
            gap = f"（差 {quote.gap_pct:+.2f}%）" if quote.gap_pct is not None else ""
            lines.append(f"- {quote.name}：{quote.price:.2f}{gap}。{quote.detail}")
        else:
            lines.append(f"- {quote.name}：不可用。{quote.detail}")
    return [*lines, ""]


def _md(report: Report, bundle: Bundle, zhuge: ZhugeView, butcher: ButcherView) -> str:
    bull = "\n".join(f"- {item}" for item in report.bull) or "- 無"
    bear = "\n".join(f"- {item}" for item in report.bear) or "- 無"
    risks = "\n".join(f"- {item}" for item in report.risks)
    gates = "\n".join(f"- [{gate.status}] {gate.rule}：{gate.detail}" for gate in report.gates)
    ind = bundle.indicators
    return "\n".join(
        [
            f"# {report.ticker} 投研報告",
            "",
            f"- 股票代碼：{report.ticker}",
            f"- 分析時間：{report.analyzed_at}",
            f"- 當前價格：{px(report.price)}",
            f"- 名稱：{report.name}",
            f"- 板塊：{report.sector}",
            f"- 資料：{SOURCE_LABEL.get(report.source, report.source)}。{report.source_note}",
            f"- 宏觀分數：{signed(report.macro_score)}（{report.regime}）",
            f"- 資金分數：{signed(report.flow_score)}（{report.phase}）",
            f"- 消息可信度：{report.credibility}",
            f"- 最終置信度：{report.confidence}%",
            f"- 操作建議：{report.action}",
            f"- 進場區間：{report.entry}",
            f"- 止損點：{report.stop}",
            f"- 獲利目標：{report.targets}",
            f"- 建議倉位：{report.position}",
            f"- 持有週期：{report.horizon}",
            "",
            "## 技術面摘要",
            "",
            report.tech_summary,
            "",
            f"MA20 {px(ind.ma20)} · MA50 {px(ind.ma50)} · MA200 {px(ind.ma200)}",
            "",
            "## 諸葛 · 宏觀策略官",
            "",
            zhuge.narrative,
            "",
            zhuge.sector_impact,
            "",
            "## 屠夫 · 資金情緒官",
            "",
            butcher.narrative,
            "",
            "## 獨狼 · 個股操盤官",
            "",
            report.lone_text,
            "",
            f"風控覆寫前的方向：{report.action_raw}。",
            "",
            "## 紅軍論點",
            "",
            "紅軍是多方，只找支持買入的證據。",
            "",
            bull,
            "",
            "## 藍軍論點",
            "",
            "藍軍是空方，只找風險和反駁。",
            "",
            bear,
            "",
            "## 仲裁",
            "",
            report.judge_text,
            "",
            "## 風控閘門",
            "",
            gates,
            "",
            *_quotes_md(report),
            "## 風險提示",
            "",
            risks,
            "",
            "研究輔助輸出。沒有連接券商，不會下單。",
            "",
        ]
    )


def build_report(
    *,
    analyzed_at: str,
    bundle: Bundle,
    zhuge: ZhugeView,
    butcher: ButcherView,
    raw: Plan,
    final: Plan,
    debate: DebateView,
    gates: list[Gate],
    logs: list[str],
) -> Report:
    action = final.action
    risks = _risks(bundle, raw, action) + gap_warnings(bundle.quotes)
    ind = bundle.indicators
    buying = action == "買入"
    price = bundle.price
    report = Report(
        ticker=bundle.ticker,
        analyzed_at=analyzed_at,
        name=bundle.name,
        sector=bundle.sector,
        price=price,
        source=bundle.source,
        source_note=bundle.source_note,
        macro_score=zhuge.score,
        regime=zhuge.regime,
        flow_score=butcher.score,
        phase=butcher.phase,
        credibility=butcher.credibility,
        tech_summary=final.tech_summary or raw.tech_summary,
        bull=debate.bull,
        bear=debate.bear,
        confidence=debate.confidence,
        action=action,
        action_raw=raw.action,
        entry=_entry(action, final),
        stop=_stop(action, final),
        targets=_targets(action, final),
        position=_position(action, final),
        horizon=final.horizon if action == "買入" else "不適用",
        risks=risks,
        gates=gates,
        markdown="",
        logs=logs,
        spark=[bar.close for bar in bundle.bars[-140:]],
        completeness=bundle.completeness,
        missing=bundle.missing,
        zhuge_text=zhuge.narrative,
        sector_impact=zhuge.sector_impact,
        butcher_text=butcher.narrative,
        lone_text=raw.tech_summary,
        judge_text=debate.narrative,
        quotes=bundle.quotes,
        levels={
            "entry_low": final.entry_low if buying else None,
            "entry_high": final.entry_high if buying else None,
            "stop": final.stop if buying else None,
            "target1": final.target1 if buying else None,
            "target2": final.target2 if buying else None,
        },
        indicators={
            "ma20": ind.ma20,
            "ma50": ind.ma50,
            "ma200": ind.ma200,
            "rsi": ind.rsi,
            "macd": ind.macd,
            "macdSignal": ind.macd_signal,
            "macdHist": ind.macd_hist,
            "atr": ind.atr,
            "atrPct": (ind.atr / price) if ind.atr and price else None,
        },
    )
    report.markdown = _md(report, bundle, zhuge, butcher)
    return report
