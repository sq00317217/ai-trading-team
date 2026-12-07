#!/usr/bin/env python3
"""AI 投研團隊即時研究輔助。只出報告，不下單。"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from dotenv import load_dotenv  # noqa: E402
from ai_trading_team.pipeline import run  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="AI 投研團隊：輸入代碼，輸出即時研究報告")
    parser.add_argument("--ticker", required=True, help="美股代碼，例如 NVDA")
    parser.add_argument("--output", help="把 Markdown 寫到這個路徑")
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    try:
        report = run(args.ticker, "live")
    except Exception as exc:
        print(f"即時資料分析失敗：{exc}", file=sys.stderr)
        return 1
    sys.stdout.write(report.markdown)
    if args.output:
        dest = Path(args.output)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(report.markdown, encoding="utf-8")
        print(f"\n已寫入 {dest}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
