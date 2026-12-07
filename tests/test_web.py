from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ai_trading_team.indicators import rsi_wilder, sma  # noqa: E402
from ai_trading_team.web import RequestError, analyze, analyze_url, parse_request  # noqa: E402


class ParseRequestTest(unittest.TestCase):
    def test_accepts_common_tickers(self) -> None:
        self.assertEqual(parse_request(" nvda ", "mock"), ("NVDA", "mock"))
        self.assertEqual(parse_request("BRK.B", None), ("BRK.B", "live"))
        self.assertEqual(parse_request("BRK-B", "live"), ("BRK-B", "live"))

    def test_rejects_bad_tickers(self) -> None:
        for ticker in ("", "NVDA;rm", "<script>", "TOOLONGX", "1234"):
            with self.subTest(ticker=ticker), self.assertRaises(RequestError):
                parse_request(ticker, "live")

    def test_rejects_unknown_mode(self) -> None:
        with self.assertRaises(RequestError):
            parse_request("NVDA", "broker")


class AnalyzeTest(unittest.TestCase):
    def test_mock_report_is_json_serialisable(self) -> None:
        status, body = analyze("NVDA", "mock")
        self.assertEqual(status, 200)
        self.assertTrue(body["markdown"].startswith("# NVDA 投研報告"))
        self.assertIn(body["action"], {"買入", "減倉", "觀望", "資料不足，觀望"})
        json.dumps(body, ensure_ascii=False)
        for gate in body["gates"]:
            self.assertEqual(set(gate), {"rule", "status", "detail"})

    def test_bad_input_returns_400(self) -> None:
        status, body = analyze("", "mock")
        self.assertEqual(status, 400)
        self.assertIn("error", body)

    def test_query_string_is_routed(self) -> None:
        status, body = analyze_url("/api/analyze?ticker=AAPL&mode=mock")
        self.assertEqual(status, 200)
        self.assertEqual(body["ticker"], "AAPL")


class IndicatorTest(unittest.TestCase):
    def test_sma_uses_last_window(self) -> None:
        self.assertEqual(sma(list(range(1, 21)), 20), 10.5)
        self.assertIsNone(sma([1.0, 2.0], 3))

    def test_rsi_is_100_when_price_only_rises(self) -> None:
        closes = [float(i) for i in range(1, 40)]
        self.assertEqual(rsi_wilder(closes), 100.0)


if __name__ == "__main__":
    unittest.main()
