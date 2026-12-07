import unittest

from ai_trading_team.data.public_sources import (
    SourceUnavailable,
    _google_price,
    gap_warnings,
    tv_rating,
    with_gap,
)
from ai_trading_team.models import SourceQuote


class GooglePriceTest(unittest.TestCase):
    def test_reads_data_attribute(self):
        html = '<div data-last-price="138.81" data-currency-code="USD">'
        self.assertEqual(_google_price(html), 138.81)

    def test_reads_headline_span(self):
        html = '<span jsname="Pdsbrc" class=""><span>$1,234.50</span></span>'
        self.assertEqual(_google_price(html), 1234.5)

    def test_skips_header_indices(self):
        html = (
            "<title>NVIDIA Corp (NVDA) Stock Price &amp; News - Google Finance</title>"
            '<span jsname="Pdsbrc" class=""><span>1,113.41</span></span>'
            '<div class="x">NVIDIA Corp</div>'
            '<span jsname="Pdsbrc" class=""><span>$138.81</span></span>'
        )
        self.assertEqual(_google_price(html), 138.81)

    def test_rejects_non_usd(self):
        with self.assertRaises(SourceUnavailable):
            _google_price('<span jsname="Pdsbrc" class=""><span>HK$12.30</span></span>')

    def test_missing_price(self):
        self.assertIsNone(_google_price("<html></html>"))


class GapTest(unittest.TestCase):
    def test_gap_and_warning(self):
        quote = with_gap(SourceQuote(name="X", status="ok", price=103.0), 100.0)
        self.assertAlmostEqual(quote.gap_pct, 3.0)
        self.assertEqual(len(gap_warnings([quote])), 1)

    def test_small_gap_and_unavailable_ignored(self):
        close = with_gap(SourceQuote(name="A", status="ok", price=100.5), 100.0)
        off = SourceQuote(name="B", status="unavailable")
        self.assertEqual(gap_warnings([close, off]), [])

    def test_rating_labels(self):
        self.assertEqual(tv_rating(0.6), "強力買入")
        self.assertEqual(tv_rating(0.0), "中性")
        self.assertEqual(tv_rating(-0.7), "強力賣出")
        self.assertEqual(tv_rating(None), "無評級")


if __name__ == "__main__":
    unittest.main()
