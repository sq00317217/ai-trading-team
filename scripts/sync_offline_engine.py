#!/usr/bin/env python3
"""把 src/ai_trading_team 複製到 public/py/，供瀏覽器內的 Pyodide 載入。

修改 src 後執行一次：python3 scripts/sync_offline_engine.py
tests/test_offline.py 會檢查兩份程式是否一致。
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src" / "ai_trading_team"
PUBLIC_PY = ROOT / "public" / "py"
TARGET = PUBLIC_PY / "ai_trading_team"
MANIFEST = PUBLIC_PY / "manifest.json"


def source_files() -> list[Path]:
    return sorted(path for path in SOURCE.rglob("*.py") if "__pycache__" not in path.parts)


def sync() -> list[str]:
    if TARGET.exists():
        shutil.rmtree(TARGET)
    relative_names: list[str] = []
    for source in source_files():
        relative = source.relative_to(SOURCE)
        destination = TARGET / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        relative_names.append(f"ai_trading_team/{relative.as_posix()}")
    MANIFEST.write_text(
        json.dumps({"files": relative_names}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return relative_names


if __name__ == "__main__":
    print(f"已同步 {len(sync())} 個檔案到 {TARGET.relative_to(ROOT)}")
