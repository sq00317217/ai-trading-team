from __future__ import annotations

from ai_trading_team.classify import clamp_int
from ai_trading_team.models import Bundle, ButcherView
from ai_trading_team.sentiment import overall_credibility


def _mean(values: list[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)


def analyze(bundle: Bundle) -> ButcherView:
    bars = bundle.bars
    price = bundle.price or (bars[-1].close if bars else 0)
    ind = bundle.indicators
    score = 0
    lines: list[str] = []

    ret5 = 0.0
    vol_ratio = 1.0
    if len(bars) >= 6 and bars[-6].close:
        ret5 = price / bars[-6].close - 1
    if len(bars) >= 20:
        recent = _mean([bar.volume for bar in bars[-5:]])
        base = _mean([bar.volume for bar in bars[-20:]])
        vol_ratio = recent / base if base else 1.0

    if ret5 > 0.02 and 0.9 <= vol_ratio <= 1.35:
        phase = "吸籌"
        score += 16
        lines.append(f"近五日漲 {ret5 * 100:.1f}%，量能 {vol_ratio:.2f} 倍，像是有人沿著均線接，不是高潮。")
    elif ret5 > 0.04 and vol_ratio > 1.45 and ind.ma20 and price > ind.ma20 * 1.05:
        phase = "派發"
        score -= 18
        lines.append(f"近五日漲 {ret5 * 100:.1f}% 且量能 {vol_ratio:.2f} 倍，價格又離 MA20 偏遠，比較像派發。")
    elif ret5 < -0.025 and vol_ratio < 0.95:
        phase = "洗盤"
        score += 10
        lines.append(f"近五日跌 {ret5 * 100:.1f}% ，量能只有 {vol_ratio:.2f} 倍，下跌沒有放量，先看成洗盤。")
    elif ret5 < -0.03 and vol_ratio > 1.25:
        phase = "派發"
        score -= 22
        lines.append(f"近五日跌 {ret5 * 100:.1f}% 且量能 {vol_ratio:.2f} 倍，下跌有量，派發的機率高於洗盤。")
    else:
        phase = "觀望"
        lines.append(f"近五日報酬 {ret5 * 100:.1f}%，量能 {vol_ratio:.2f} 倍，資金沒有給出單邊動作。")

    if ind.ma20:
        if price > ind.ma20:
            score += 8
            lines.append("價格在 MA20 之上，短線籌碼還沒壞。")
        else:
            score -= 8
            lines.append("價格在 MA20 之下，短線承接不足。")
    if ind.ma50:
        score += 6 if price > ind.ma50 else -6

    opt = bundle.options
    if opt.available and opt.put_call_volume is not None:
        pcr = opt.put_call_volume
        lines.append(
            f"近月 Put/Call 成交量比 {pcr:.2f}。"
            f" Call 成交 {opt.call_volume:,.0f}，Put 成交 {opt.put_volume:,.0f}。"
        )
        if opt.call_oi or opt.put_oi:
            lines.append(f"未平倉 Call {opt.call_oi:,.0f} / Put {opt.put_oi:,.0f}。{opt.note}")
        if pcr < 0.5:
            score -= 6
            lines.append("買權過擠，短線情緒偏熱，反向風險上升。")
        elif pcr < 0.8:
            score += 10
            lines.append("買權略占優，還沒到擁擠。")
        elif pcr > 1.25:
            score -= 12
            lines.append("賣權明顯偏多，保護盤或看空盤在增加。")
        else:
            lines.append("多空期權大致平衡。")
        if opt.unusual:
            for item in opt.unusual[:3]:
                score += 5 if item.side == "Call" else -5
                oi = f"，未平倉 {item.open_interest:,.0f}" if item.open_interest else ""
                lines.append(
                    f"異常：{item.side} {item.strike:.2f} 成交 {item.volume:,.0f}{oi}。{item.note}。"
                )
        else:
            lines.append("沒有看到足以稱為異常的單筆期權成交。")
    else:
        score -= 4
        lines.append("期權資料缺失，資金判斷少一條腿，分數保守下修。")

    if bundle.news:
        sentiments = [item.sentiment for item in bundle.news]
        avg = _mean(sentiments)
        score += int(round(avg * 18))
        credibility = overall_credibility([item.credibility for item in bundle.news])
        tone = "偏多" if avg > 0.2 else "偏空" if avg < -0.2 else "中性"
        lines.append(f"新聞語調{tone}。")
        for item in bundle.news[:3]:
            lines.append(f"[{item.credibility}] {item.source}：{item.title}")
    else:
        credibility = "低"
        score -= 6
        lines.append("沒有足夠新聞，消息可信度直接記為低。")

    return ButcherView(clamp_int(score), phase, credibility, "\n".join(lines))
