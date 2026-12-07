from __future__ import annotations

from ai_trading_team.classify import clamp
from ai_trading_team.models import Bundle, ButcherView, DebateView, Plan, ZhugeView


def analyze(
    bundle: Bundle,
    zhuge: ZhugeView,
    butcher: ButcherView,
    plan: Plan,
) -> DebateView:
    bull: list[tuple[str, float]] = []
    bear: list[tuple[str, float]] = []
    ind = bundle.indicators
    price = bundle.price

    if zhuge.score >= 20:
        bull.append((f"宏觀分數 {zhuge.score:+d}，環境是{zhuge.regime}。", 2))
    elif zhuge.score <= -20:
        bear.append((f"宏觀分數 {zhuge.score:+d}，環境是{zhuge.regime}。", 2.4))
    else:
        bear.append((f"宏觀只到 {zhuge.score:+d}，{zhuge.regime}，沒有順風可吃。", 1))

    if butcher.phase == "吸籌":
        bull.append(("資金階段判為吸籌，下跌沒有伴隨放量出貨。", 2))
    elif butcher.phase == "洗盤":
        bull.append(("量縮下跌，比較像洗盤而不是出貨。", 1.4))
    elif butcher.phase == "派發":
        bear.append(("資金階段判為派發，上漲或下跌都帶著出貨特徵。", 2.6))
    else:
        bear.append(("資金沒有方向，缺少主動買盤。", 1))

    if butcher.score >= 15:
        bull.append((f"資金分數 {butcher.score:+d}。", 1.5))
    elif butcher.score <= -15:
        bear.append((f"資金分數 {butcher.score:+d}。", 1.8))

    if butcher.credibility == "低":
        bear.append(("消息可信度低，不能用新聞給方向加分。", 1.6))
    elif butcher.credibility == "高":
        bull.append(("消息來源以一線通訊社為主，可信度高。", 1))

    if ind.ma20 and ind.ma50 and ind.ma200 and price:
        if price > ind.ma20 > ind.ma50 > ind.ma200:
            bull.append(("價格在 MA20、MA50、MA200 之上，均線多頭。", 2))
        if price < ind.ma20:
            bear.append(("價格失守 MA20。", 1.6))
        if price < ind.ma200:
            bear.append(("價格在 MA200 之下，波段結構是空的。", 2))

    if ind.rsi is not None:
        if 45 <= ind.rsi <= 68:
            bull.append((f"RSI {ind.rsi:.0f}，有趨勢但還沒有過熱。", 1.2))
        elif ind.rsi > 75:
            bear.append((f"RSI {ind.rsi:.0f}，短線過熱。", 1.6))
        elif ind.rsi < 35:
            bear.append((f"RSI {ind.rsi:.0f}，弱勢還沒止穩。", 1.2))

    if ind.macd_hist is not None:
        if ind.macd_hist > 0:
            bull.append(("MACD 柱在零軸上。", 1.2))
        else:
            bear.append(("MACD 柱在零軸下。", 1.2))

    if bundle.options.put_call_volume is not None:
        pcr = bundle.options.put_call_volume
        if pcr < 0.8:
            bull.append((f"Put/Call 成交量比 {pcr:.2f}，買權較活躍。", 1))
        elif pcr > 1.15:
            bear.append((f"Put/Call 成交量比 {pcr:.2f}，保護與看空盤偏多。", 1.4))

    if bundle.macro.us10y is not None and bundle.macro.us10y > 4.8 and bundle.sector == "科技":
        bear.append((f"十年期 {bundle.macro.us10y:.2f}% 高於 4.8%，科技股估值要打折。", 2))
    if bundle.macro.vix is not None and bundle.macro.vix > 22:
        bear.append((f"VIX {bundle.macro.vix:.1f}，指數層的避險在升高。", 1.4))

    if plan.rationale.startswith("現價離"):
        bear.append(("價格偏離 MA20 超過 7%，現價不是好的進場位置。", 1.8))

    if bundle.missing:
        bear.append(("資料有缺口：" + "、".join(bundle.missing) + "。", 1.5))

    if not bull:
        bull.append(("沒有足夠的主動做多證據。", 0.4))
    if not bear:
        bear.append(("沒有額外的結構性風險，但仍需遵守倉位上限。", 0.4))

    bull_w = sum(weight for _, weight in bull)
    bear_w = sum(weight for _, weight in bear)
    raw = 50 + plan.composite * 0.30 + (bull_w - bear_w) * 3.2
    if bull_w >= 3 and bear_w >= 3:
        raw -= min(bull_w, bear_w) * 2.0
    confidence = int(round(clamp(raw, 0, 100)))
    tilt = "偏多" if bull_w > bear_w + 1 else "偏空" if bear_w > bull_w + 1 else "拉鋸"
    narrative = (
        f"紅軍 {len(bull)} 點、權重 {bull_w:.1f}；藍軍 {len(bear)} 點、權重 {bear_w:.1f}。"
        f"淨證據{tilt}。綜合分 {plan.composite:.0f}。仲裁置信度 {confidence}%。"
    )
    return DebateView(
        bull=[text for text, _ in bull],
        bear=[text for text, _ in bear],
        bull_weight=bull_w,
        bear_weight=bear_w,
        confidence=confidence,
        narrative=narrative,
    )
