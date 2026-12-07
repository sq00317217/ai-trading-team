#!/usr/bin/env python3
"""AI 投研團隊決策輔助。只出報告，不下單。"""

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
    parser = argparse.ArgumentParser(description="AI 投研團隊：輸入代碼，輸出操盤報告")
    parser.add_argument("--ticker", required=True, help="美股代碼，例如 NVDA")
    parser.add_argument(
        "--mode",
        choices=("live", "mock"),
        default="live",
        help="live 使用公開行情；mock 不連網",
    )
    parser.add_argument("--output", help="把 Markdown 寫到這個路徑")
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        datefmt="%H:%M:%S",
    )
    report = run(args.ticker, args.mode)
    sys.stdout.write(report.markdown)
    if args.output:
        dest = Path(args.output)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(report.markdown, encoding="utf-8")
        print(f"\n已寫入 {dest}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
