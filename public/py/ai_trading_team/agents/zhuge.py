from __future__ import annotations

from ai_trading_team.classify import clamp_int, px
from ai_trading_team.models import Bundle, ZhugeView


def _yield_clause(us10y: float | None) -> tuple[int, str]:
    if us10y is None:
        return 0, "十年期美債殖利率缺資料，這一部分不加不減。"
    if us10y < 3.6:
        return 25, f"十年期 {us10y:.2f}% 偏低，對長久期資產是順風。"
    if us10y < 4.2:
        return 10, f"十年期 {us10y:.2f}% 處於可接受區間。"
    if us10y < 4.6:
        return -8, f"十年期 {us10y:.2f}% 偏高，估值容錯變小。"
    if us10y < 4.8:
        return -18, f"十年期 {us10y:.2f}% 貼近 4.8% 門檻，科技股開始被壓縮。"
    return -32, f"十年期 {us10y:.2f}% 高於 4.8%，這是科技股的硬約束，不是背景雜訊。"


def _vix_clause(vix: float | None) -> tuple[int, str]:
    if vix is None:
        return 0, "VIX 缺資料。"
    if vix < 14:
        return 35, f"VIX {vix:.1f}，波動很低，市場在承擔風險。"
    if vix < 18:
        return 18, f"VIX {vix:.1f}，風險偏好仍在，但不是極端平靜。"
    if vix < 22:
        return 0, f"VIX {vix:.1f}，波動中性。"
    if vix < 25:
        return -18, f"VIX {vix:.1f}，避險需求升溫，還沒到強制降倉線。"
    if vix < 32:
        return -35, f"VIX {vix:.1f}，已超過 25，倉位必須下降。"
    return -55, f"VIX {vix:.1f}，壓力區，先活下來再談方向。"


def _fed_clause(view: str) -> tuple[int, str]:
    if view.startswith("鴿"):
        return 18, view
    if view.startswith("鷹"):
        return -18, view
    if view.startswith("中"):
        return 0, view
    return 0, view


def analyze(bundle: Bundle) -> ZhugeView:
    macro = bundle.macro
    parts: list[str] = []
    score = 0
    for delta, text in (
        _vix_clause(macro.vix),
        _yield_clause(macro.us10y),
        _fed_clause(macro.fed_view),
    ):
        score += delta
        parts.append(text)
    score_i = clamp_int(score)
    if score_i >= 25:
        regime = "風險偏好"
    elif score_i <= -25:
        regime = "風險規避"
    else:
        regime = "震盪"

    if regime == "風險偏好":
        impact = [
            "科技股：流動性寬鬆時彈性最大，但樂觀若已反映在價格裡，追價容易回吐。",
            "金融股：風險偏好通常帶來成交與信用回暖；殖利率若同步下行，淨息差不一定擴張。",
            "小型股：融資環境改善時彈性高於權值，波動也更大。",
        ]
    elif regime == "風險規避":
        impact = [
            "科技股：久期長，避險時首當其衝，高殖利率會再壓估值。",
            "金融股：信用利差走闊不利，高殖利率對淨息差有一點緩衝。",
            "小型股：流動性收縮時，跌幅通常深於權值。",
        ]
    else:
        impact = [
            "科技股：區間為主，由殖利率和個股財報決定，不宜用單一方向押整個板塊。",
            "金融股：殖利率高檔震盪時，看利差，不看指數漲跌。",
            "小型股：趨勢資金不足，波動放大但方向不明。",
        ]
    if macro.us10y is not None and macro.us10y > 4.8:
        impact.append(f"十年期 {macro.us10y:.2f}% 已高於 4.8%，科技股倉位依風控再降 20%。")
    if macro.vix is not None and macro.vix > 25:
        impact.append(f"VIX {macro.vix:.1f} 高於 25，全部倉位依風控再降 30%。")
    if bundle.price is not None:
        parts.append(f"個股現價 {px(bundle.price)} 不進入宏觀分數。這一席不給買賣點。")
    return ZhugeView(score_i, regime, "\n".join(parts), "\n".join(impact))
