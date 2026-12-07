#!/usr/bin/env python3
"""本機預覽：public/ 靜態頁面加上 /api/analyze。與 Vercel 上的 api/analyze.py 共用同一套邏輯。"""

from __future__ import annotations

import argparse
import json
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "public"
sys.path.insert(0, str(ROOT / "src"))

from dotenv import load_dotenv  # noqa: E402

from ai_trading_team.web import ANALYZE_PATH, analyze_url  # noqa: E402


SimpleHTTPRequestHandler.extensions_map.update(
    {
        ".wasm": "application/wasm",
        ".mjs": "text/javascript",
        ".webmanifest": "application/manifest+json",
        ".zip": "application/zip",
    }
)


class DeskHandler(SimpleHTTPRequestHandler):
    def do_GET(self) -> None:
        if urlsplit(self.path).path != ANALYZE_PATH:
            super().do_GET()
            return
        status, body = analyze_url(self.path)
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def end_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        super().end_headers()


def main() -> int:
    parser = argparse.ArgumentParser(description="投研會網頁預覽")
    parser.add_argument("--host", default="127.0.0.1", help="同 Wi-Fi 的手機請用 0.0.0.0")
    parser.add_argument("--port", type=int, default=3000)
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    server = ThreadingHTTPServer((args.host, args.port), partial(DeskHandler, directory=str(PUBLIC)))
    print(f"投研會已啟動：http://{args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
