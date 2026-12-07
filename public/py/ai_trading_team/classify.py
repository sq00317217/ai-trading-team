from __future__ import annotations

TECH = {
    "NVDA", "AAPL", "MSFT", "META", "GOOGL", "GOOG", "AMZN", "AMD", "AVGO",
    "TSM", "TSLA", "ORCL", "PLTR", "SMCI", "ARM", "MU", "INTC", "QCOM", "CRM",
    "NFLX", "SHOP", "SNOW", "NOW", "PANW", "CRWD", "ADBE", "AMAT", "LRCX",
    "KLAC", "MRVL", "DELL", "IBM", "UBER", "APP",
}
FIN = {
    "JPM", "BAC", "GS", "MS", "WFC", "C", "BLK", "SCHW", "AXP", "V", "MA",
    "BX", "KKR", "COF", "USB", "PNC", "SPGI", "ICE", "CME",
}
SMALL = {"IONQ", "SOUN", "RGTI", "BBAI", "AEVA", "SERV", "LUNR", "OKLO"}

NAMES = {
    "NVDA": "NVIDIA",
    "AAPL": "Apple",
    "MSFT": "Microsoft",
    "TSLA": "Tesla",
    "META": "Meta Platforms",
    "AMZN": "Amazon",
    "AMD": "AMD",
    "GOOGL": "Alphabet",
    "JPM": "JPMorgan",
    "AVGO": "Broadcom",
}


def sector_of(ticker: str) -> str:
    symbol = ticker.upper()
    if symbol in TECH:
        return "科技"
    if symbol in FIN:
        return "金融"
    if symbol in SMALL:
        return "小型"
    return "其他"


def fallback_name(ticker: str) -> str:
    return NAMES.get(ticker.upper(), ticker.upper())


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def clamp_int(value: float) -> int:
    return int(round(clamp(value, -100, 100)))


def signed(value: int) -> str:
    return f"{value:+d}"


def pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def px(value: float | None) -> str:
    if value is None:
        return "—"
    if value >= 1000:
        return f"{value:,.2f}"
    return f"{value:.2f}"


def yield_pct(raw: float) -> float:
    # 舊版 Yahoo ^TNX 會把殖利率乘 10；新版已是百分數。大於 20 視為舊刻度。
    if raw > 20:
        return raw / 10
    return raw
