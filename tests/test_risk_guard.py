from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ai_trading_team.agents.risk_guard import apply_risk_guard  # noqa: E402
from ai_trading_team.models import (  # noqa: E402
    Bundle,
    DebateView,
    Indicators,
    MacroSnap,
    OptionsSnap,
    Plan,
)


def bundle(missing: list[str], vix: float, us10y: float, sector: str = "科技") -> Bundle:
    return Bundle(
        ticker="NVDA",
        name="NVIDIA",
        sector=sector,
        price=100,
        post_price=None,
        bars=[],
        indicators=Indicators(),
        news=[],
        options=OptionsSnap(available=True),
        macro=MacroSnap(us10y=us10y, vix=vix, bill=4.2, fed_view="中性", available=True),
        completeness=1 - len(missing) / 10,
        missing=missing,
        source="mock",
        source_note="",
    )


def plan(action: str = "買入", position: float = 6, stop_pct: float = 0.05) -> Plan:
    return Plan(
        action=action,
        tech_summary="測試",
        composite=40,
        tech_score=40,
        entry_low=98,
        entry_high=101,
        stop=95,
        stop_pct=stop_pct,
        target1=108,
        target2=116,
        position_pct=position,
        horizon="5–12 個交易日",
        rationale="測試",
    )


def debate(confidence: int) -> DebateView:
    return DebateView(["多"], ["空"], 2, 2, confidence, "測試")


class RiskGuardTest(unittest.TestCase):
    def test_confidence_blocks_buy(self) -> None:
        final, gates = apply_risk_guard(plan(), debate(55), bundle([], 16, 4.2))
        self.assertEqual(final.action, "觀望")
        self.assertEqual(final.position_pct, 0)
        self.assertTrue(any(g.rule.startswith("置信") and g.status == "攔截" for g in gates))

    def test_missing_data_blocks(self) -> None:
        final, gates = apply_risk_guard(
            plan(),
            debate(90),
            bundle(["新聞", "期權", "MA200", "宏觀"], 16, 4.2),
        )
        self.assertEqual(final.action, "資料不足，觀望")
        self.assertEqual(final.position_pct, 0)
        self.assertTrue(any(g.status == "攔截" and g.rule == "資料完整度" for g in gates))

    def test_exactly_30_percent_missing_is_allowed(self) -> None:
        final, _ = apply_risk_guard(
            plan(),
            debate(80),
            bundle(["新聞", "期權", "MA200"], 16, 4.2),
        )
        self.assertEqual(final.action, "買入")

    def test_position_cap(self) -> None:
        final, gates = apply_risk_guard(plan(position=12), debate(80), bundle([], 16, 4.2))
        self.assertLessEqual(final.position_pct, 8)
        self.assertTrue(any(g.rule.startswith("單筆") and g.status == "已執行" for g in gates))

    def test_stop_widens_and_tightens(self) -> None:
        wide, _ = apply_risk_guard(plan(stop_pct=0.01), debate(80), bundle([], 16, 4.2))
        self.assertAlmostEqual(wide.stop_pct or 0, 0.03, places=2)
        tight, _ = apply_risk_guard(plan(stop_pct=0.15), debate(80), bundle([], 16, 4.2))
        self.assertAlmostEqual(tight.stop_pct or 0, 0.10, places=2)

    def test_vix_and_yield_stack_under_cap(self) -> None:
        final, gates = apply_risk_guard(plan(position=12), debate(90), bundle([], 28, 5.0))
        self.assertLessEqual(final.position_pct, 8)
        self.assertAlmostEqual(final.position_pct, 4.5, places=1)
        statuses = {g.rule: g.status for g in gates}
        self.assertEqual(statuses["VIX 25 降倉"], "已執行")
        self.assertEqual(statuses["殖利率 4.8% 科技降倉"], "已執行")

    def test_yield_haircut_skips_banks(self) -> None:
        final, gates = apply_risk_guard(
            plan(position=8),
            debate(90),
            bundle([], 16, 5.1, sector="金融"),
        )
        self.assertAlmostEqual(final.position_pct, 8.0, places=1)
        hit = next(g for g in gates if g.rule.startswith("殖利率"))
        self.assertEqual(hit.status, "通過")


if __name__ == "__main__":
    unittest.main()
