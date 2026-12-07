from __future__ import annotations

from ai_trading_team.classify import clamp, clamp_int, px
from ai_trading_team.models import Bundle, ButcherView, Plan, ZhugeView


def _num(value: float | None, digits: int = 1) -> str:
    if value is None:
        return "—"
    return f"{value:.{digits}f}"


def analyze(bundle: Bundle, zhuge: ZhugeView, butcher: ButcherView) -> Plan:
    price = bundle.price
    ind = bundle.indicators
    tech = 0
    bits: list[str] = []
    if price is None or not bundle.bars:
        return Plan(
            action="觀望",
            tech_summary="沒有價格，技術面無法計算。",
            composite=0,
            tech_score=0,
            entry_low=None,
            entry_high=None,
            stop=None,
            stop_pct=None,
            target1=None,
            target2=None,
            position_pct=0,
            horizon="不適用",
            rationale="缺價格。",
        )

    if ind.ma20 and price > ind.ma20:
        tech += 12
    elif ind.ma20:
        tech -= 12
    if ind.ma50 and price > ind.ma50:
        tech += 12
    elif ind.ma50:
        tech -= 12
    if ind.ma200 and price > ind.ma200:
        tech += 16
    elif ind.ma200:
        tech -= 16
    if ind.ma20 and ind.ma50 and ind.ma200:
        if ind.ma20 > ind.ma50 > ind.ma200:
            tech += 18
            stack = "均線多頭排列"
        elif ind.ma20 < ind.ma50 < ind.ma200:
            tech -= 18
            stack = "均線空頭排列"
        else:
            stack = "均線糾結"
    else:
        stack = "均線樣本不足"
    if ind.rsi is not None:
        if 40 <= ind.rsi <= 65:
            tech += 10
        elif ind.rsi > 75:
            tech -= 16
        elif ind.rsi < 30:
            tech += 6
    if ind.macd_hist is not None:
        tech += 12 if ind.macd_hist > 0 else -10
    if ind.macd is not None and ind.macd_signal is not None and ind.macd > ind.macd_signal:
        tech += 6

    tech_score = clamp_int(tech)
    composite = tech_score * 0.45 + zhuge.score * 0.25 + butcher.score * 0.30
    extended = bool(ind.ma20 and price > ind.ma20 * 1.07)

    if butcher.phase == "派發" and composite <= -10:
        action = "避開"
    elif butcher.phase == "派發" and composite < 25:
        action = "減倉"
    elif extended and composite < 55:
        action = "觀望"
    elif composite >= 28 and butcher.phase != "派發":
        action = "買入"
    elif composite <= -28:
        action = "避開"
    else:
        action = "觀望"

    atr_pct = (ind.atr / price) if ind.atr else None
    if extended and ind.ma20:
        entry_low = ind.ma20 * 0.99
        entry_high = ind.ma20 * 1.01
        entry_note = "現價離 MA20 超過 7%，只接回檔，不追。"
    else:
        entry_low = price * 0.985
        entry_high = price * 1.005
        entry_note = "現價附近即可試倉。"
    if action != "買入" and not extended:
        entry_note = "未達買入條件，不給進場價。"
    ref = price if entry_low <= price <= entry_high else (entry_low + entry_high) / 2
    raw_dist = (1.5 * ind.atr / ref) if ind.atr else 0.05
    stop_pct = raw_dist
    stop = ref * (1 - raw_dist)
    target1 = ref * (1 + max(0.04, stop_pct * 1.4))
    target2 = ref * (1 + max(0.08, stop_pct * 2.4))

    if atr_pct is None:
        horizon = "不適用"
    elif atr_pct < 0.025:
        horizon = "10–20 個交易日"
    elif atr_pct < 0.04:
        horizon = "5–12 個交易日"
    else:
        horizon = "2–5 個交易日（波動大，縮短持有）"

    # 信心出來之前先給一個基準倉，風控閘門會再砍。
    position = clamp(2 + max(composite, 0) / 20, 2, 6)

    bits.append(
        f"收盤 {px(price)}。MA20 {_num(ind.ma20)}，MA50 {_num(ind.ma50)}，MA200 {_num(ind.ma200)}。{stack}。"
    )
    bits.append(
        f"RSI {_num(ind.rsi)}，MACD {_num(ind.macd, 2)}，信號 {_num(ind.macd_signal, 2)}，柱 {_num(ind.macd_hist, 2)}。"
    )
    if ind.atr and atr_pct is not None:
        bits.append(f"ATR {ind.atr:.2f}（{atr_pct * 100:.1f}%）。")
    if bundle.post_price and abs(bundle.post_price - price) / price > 0.002:
        bits.append(f"盤後 {px(bundle.post_price)}。")
    bits.append(entry_note)
    bits.append(
        f"技術 {tech_score:+d}，宏觀 {zhuge.score:+d}，資金 {butcher.score:+d}，綜合 {composite:.0f}。"
        f"資金階段是{butcher.phase}，所以原始方向先定為{action}。"
    )
    return Plan(
        action=action,
        tech_summary="\n".join(bits),
        composite=composite,
        tech_score=tech_score,
        entry_low=entry_low,
        entry_high=entry_high,
        stop=stop,
        stop_pct=stop_pct,
        target1=target1,
        target2=target2,
        position_pct=position,
        horizon=horizon,
        rationale=entry_note,
    )
