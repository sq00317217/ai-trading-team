from __future__ import annotations

POSITIVE = (
    "beat", "beats", "surge", "surges", "upgrade", "record", "partnership",
    "buyback", "outperform", "raise", "raises", "growth", "strong", "wins",
    "突破", "上調", "成長", "優於", "新高", "回購", "擴產", "訂單", "追加", "穩定",
    "firm", "order", "orders", "stable", "buy",
)
NEGATIVE = (
    "downgrade", "miss", "misses", "probe", "ban", "lawsuit", "slide",
    "slides", "fall", "falls", "cut", "cuts", "investigation", "tariff",
    "recall", "delay", "delays", "weak", "plunge", "plunges",
    "下滑", "下修", "調查", "管制", "訴訟", "關稅", "裁員",
)
HIGH_SOURCES = (
    "reuters", "bloomberg", "wall street journal", "wsj", "financial times",
    "cnbc", "associated press", "sec",
)
MID_SOURCES = (
    "yahoo", "barron", "marketwatch", "fortune", "forbes", "the information",
    "business insider", "nikkei", "financial times",
)


def score_headline(title: str) -> float:
    text = title.lower()
    pos = sum(1 for word in POSITIVE if word in text)
    neg = sum(1 for word in NEGATIVE if word in text)
    if pos > neg:
        return 1.0
    if neg > pos:
        return -1.0
    return 0.0


def credibility_of(source: str) -> str:
    text = source.lower()
    if any(name in text for name in HIGH_SOURCES):
        return "高"
    if any(name in text for name in MID_SOURCES):
        return "中"
    return "低"


def overall_credibility(levels: list[str]) -> str:
    if not levels:
        return "低"
    rank = {"高": 3, "中": 2, "低": 1}
    avg = sum(rank.get(level, 1) for level in levels) / len(levels)
    if avg >= 2.6:
        return "高"
    if avg >= 1.75:
        return "中"
    return "低"
