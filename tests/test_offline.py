from __future__ import annotations

import filecmp
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ai_trading_team.browser import analyze_json  # noqa: E402

SOURCE = ROOT / "src" / "ai_trading_team"
PUBLIC_PY = ROOT / "public" / "py"


class OfflineEngineTests(unittest.TestCase):
    def test_browser_entry_returns_mock_report_json(self) -> None:
        payload = json.loads(analyze_json("NVDA"))

        self.assertEqual(payload["status"], 200)
        self.assertEqual(payload["body"]["ticker"], "NVDA")
        self.assertEqual(payload["body"]["source"], "mock")
        self.assertIn("投研報告", payload["body"]["markdown"])

    def test_browser_entry_rejects_invalid_ticker(self) -> None:
        payload = json.loads(analyze_json("not a ticker!"))

        self.assertEqual(payload["status"], 400)
        self.assertIn("error", payload["body"])

    def test_public_copy_matches_source(self) -> None:
        manifest = json.loads((PUBLIC_PY / "manifest.json").read_text(encoding="utf-8"))
        source_files = sorted(
            path.relative_to(SOURCE).as_posix()
            for path in SOURCE.rglob("*.py")
            if "__pycache__" not in path.parts
        )

        self.assertEqual(manifest["files"], [f"ai_trading_team/{name}" for name in source_files])
        for name in source_files:
            self.assertTrue(
                filecmp.cmp(SOURCE / name, PUBLIC_PY / "ai_trading_team" / name, shallow=False),
                f"public/py 與 src 不一致：{name}。請執行 python3 scripts/sync_offline_engine.py",
            )


if __name__ == "__main__":
    unittest.main()
