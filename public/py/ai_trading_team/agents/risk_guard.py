from __future__ import annotations

from dataclasses import replace

from ai_trading_team.classify import clamp
from ai_trading_team.models import Bundle, DebateView, Gate, Plan


def missing_ratio(bundle: Bundle) -> float:
    return len(bundle.missing) / 10


def apply_risk_guard(plan: Plan, debate: DebateView, bundle: Bundle) -> tuple[Plan, list[Gate]]:
    """風控只改寫報告，不會送出任何委託。"""
    guarded = replace(plan)
    gates: list[Gate] = []
    blocked = False

    ratio = missing_ratio(bundle)
    if ratio > 0.30:
        blocked = True
        guarded.action = "資料不足，觀望"
        guarded.position_pct = 0
        guarded.entry_low = None
        guarded.entry_high = None
        guarded.stop = None
        guarded.target1 = None
        guarded.target2 = None
        guarded.horizon = "不適用"
        gates.append(
            Gate(
                "資料完整度",
                "攔截",
                f"缺失 {ratio * 100:.0f}%（{'、'.join(bundle.missing)}），超過 30%，禁止買入。",
            )
        )
    else:
        detail = "資料缺口在 30% 以內。"
        if bundle.missing:
            detail = f"缺少 {'、'.join(bundle.missing)}，缺失 {ratio * 100:.0f}%，未過線。"
        gates.append(Gate("資料完整度", "通過", detail))

    if debate.confidence < 60 and guarded.action != "資料不足，觀望":
        if plan.action == "觀望":
            gates.append(
                Gate(
                    "置信度 60%",
                    "通過",
                    f"置信度 {debate.confidence}%，原始方向已是觀望。",
                )
            )
        else:
            blocked = True
            guarded.action = "觀望"
            guarded.position_pct = 0
            guarded.entry_low = None
            guarded.entry_high = None
            guarded.stop = None
            guarded.target1 = None
            guarded.target2 = None
            guarded.horizon = "不適用"
            gates.append(
                Gate(
                    "置信度 60%",
                    "攔截",
                    f"置信度 {debate.confidence}% 低於 60%，原始方向「{plan.action}」改為觀望。",
                )
            )
    elif guarded.action == "資料不足，觀望":
        gates.append(Gate("置信度 60%", "通過", "資料門檻已先攔截。"))
    else:
        gates.append(Gate("置信度 60%", "通過", f"置信度 {debate.confidence}%，達到出手門檻。"))

    if blocked or guarded.action not in {"買入", "減倉"}:
        guarded.position_pct = 0
        if guarded.action not in {"減倉"}:
            guarded.entry_low = None
            guarded.entry_high = None
            guarded.stop = None
            guarded.target1 = None
            guarded.target2 = None
            guarded.horizon = "不適用"
        gates.append(Gate("單筆倉位 8%", "通過", "沒有新倉，上限未動用。"))
        gates.append(Gate("止損距離 3%–10%", "通過", "沒有掛出止損。"))
        vix = bundle.macro.vix
        vix_text = f"VIX {vix:.1f}。" if vix is not None else "VIX 缺資料。"
        gates.append(Gate("VIX 25 降倉", "通過", vix_text + "此方向不加倉。"))
        gates.append(Gate("殖利率 4.8% 科技降倉", "通過", "沒有科技股新倉可折。"))
        return guarded, gates

    if guarded.action == "減倉":
        return _guard_reduce(guarded, bundle, gates)

    # 買入
    if guarded.position_pct > 8:
        gates.append(Gate("單筆倉位 8%", "已執行", f"原倉位 {guarded.position_pct:.1f}% 壓到 8%。"))
        guarded.position_pct = 8
    else:
        gates.append(Gate("單筆倉位 8%", "通過", f"倉位 {guarded.position_pct:.1f}%，未超過 8%。"))

    if guarded.stop_pct is not None and guarded.entry_low is not None and guarded.entry_high is not None:
        raw = guarded.stop_pct
        # lonewolf 已經先夾過；這裡再強制一次，並留下紀錄。
        clamped = clamp(raw, 0.03, 0.10)
        if abs(clamped - raw) > 1e-9:
            ref = (guarded.entry_low + guarded.entry_high) / 2
            if bundle.price and guarded.entry_low <= bundle.price <= guarded.entry_high:
                ref = bundle.price
            guarded.stop_pct = clamped
            guarded.stop = ref * (1 - clamped)
            gates.append(
                Gate("止損距離 3%–10%", "已執行", f"止損距離由 {raw * 100:.1f}% 調整為 {clamped * 100:.1f}%。")
            )
        else:
            gates.append(Gate("止損距離 3%–10%", "通過", f"止損距離 {raw * 100:.1f}%，落在區間內。"))
    else:
        gates.append(Gate("止損距離 3%–10%", "攔截", "買入計畫缺少止損，撤回。"))
        guarded.action = "觀望"
        guarded.position_pct = 0

    vix = bundle.macro.vix
    if vix is not None and vix > 25 and guarded.action == "買入":
        before = guarded.position_pct
        guarded.position_pct = round(before * 0.7, 1)
        gates.append(Gate("VIX 25 降倉", "已執行", f"VIX {vix:.1f}，倉位 {before:.1f}% → {guarded.position_pct:.1f}%。"))
    else:
        shown = f"{vix:.1f}" if vix is not None else "缺"
        gates.append(Gate("VIX 25 降倉", "通過", f"VIX {shown}，未超過 25。"))

    us10y = bundle.macro.us10y
    if (
        us10y is not None
        and us10y > 4.8
        and bundle.sector == "科技"
        and guarded.action == "買入"
    ):
        before = guarded.position_pct
        guarded.position_pct = round(before * 0.8, 1)
        gates.append(
            Gate(
                "殖利率 4.8% 科技降倉",
                "已執行",
                f"十年期 {us10y:.2f}%，科技股倉位 {before:.1f}% → {guarded.position_pct:.1f}%。",
            )
        )
    else:
        if bundle.sector != "科技":
            detail = f"{bundle.sector}股不套用科技股殖利率折扣。"
        elif us10y is None:
            detail = "十年期缺資料，無法執行這條折扣。"
        else:
            detail = f"十年期 {us10y:.2f}%，未超過 4.8%。"
        gates.append(Gate("殖利率 4.8% 科技降倉", "通過", detail))

    guarded.position_pct = min(8.0, round(guarded.position_pct, 1))
    return guarded, gates


def _guard_reduce(plan: Plan, bundle: Bundle, gates: list[Gate]) -> tuple[Plan, list[Gate]]:
    plan.action = "減倉"
    plan.position_pct = 3.0
    plan.entry_low = None
    plan.entry_high = None
    plan.target1 = None
    plan.target2 = None
    plan.horizon = "不適用"
    gates.append(Gate("單筆倉位 8%", "已執行", "減倉後剩餘倉位不得超過 3%，且不加新倉。"))
    if plan.stop_pct is not None:
        raw = plan.stop_pct
        clamped = clamp(raw, 0.03, 0.10)
        if plan.stop and bundle.price:
            plan.stop = bundle.price * (1 - clamped)
        plan.stop_pct = clamped
        if abs(clamped - raw) > 1e-9:
            gates.append(
                Gate(
                    "止損距離 3%–10%",
                    "已執行",
                    f"持倉止損由 {raw * 100:.1f}% 調整為 {clamped * 100:.1f}%。",
                )
            )
        else:
            gates.append(Gate("止損距離 3%–10%", "通過", f"若仍持有，止損距離 {clamped * 100:.1f}%。"))
    else:
        gates.append(Gate("止損距離 3%–10%", "通過", "沒有可用的 ATR 止損。"))
    vix = bundle.macro.vix
    if vix is not None and vix > 25:
        plan.position_pct = round(plan.position_pct * 0.7, 1)
        gates.append(Gate("VIX 25 降倉", "已執行", f"VIX {vix:.1f}，減倉目標再降到 {plan.position_pct:.1f}%。"))
    else:
        gates.append(Gate("VIX 25 降倉", "通過", "VIX 未超過 25。"))
    us10y = bundle.macro.us10y
    if us10y is not None and us10y > 4.8 and bundle.sector == "科技":
        plan.position_pct = round(min(3.0, plan.position_pct) * 0.8, 1)
        gates.append(
            Gate("殖利率 4.8% 科技降倉", "已執行", f"科技股剩餘倉位再降至 {plan.position_pct:.1f}%。")
        )
    else:
        gates.append(Gate("殖利率 4.8% 科技降倉", "通過", "未對減倉目標再打折，或標的不是科技股。"))
    return plan, gates
