from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Bar:
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass
class Indicators:
    ma20: float | None = None
    ma50: float | None = None
    ma200: float | None = None
    rsi: float | None = None
    macd: float | None = None
    macd_signal: float | None = None
    macd_hist: float | None = None
    atr: float | None = None


@dataclass
class NewsItem:
    title: str
    source: str
    sentiment: float
    credibility: str


@dataclass
class UnusualOption:
    side: str
    strike: float
    volume: float
    open_interest: float | None
    note: str


@dataclass
class OptionsSnap:
    call_volume: float = 0
    put_volume: float = 0
    call_oi: float = 0
    put_oi: float = 0
    put_call_volume: float | None = None
    put_call_oi: float | None = None
    unusual: list[UnusualOption] = field(default_factory=list)
    available: bool = False
    note: str = ""


@dataclass
class MacroSnap:
    us10y: float | None = None
    vix: float | None = None
    bill: float | None = None
    fed_view: str = "未知"
    available: bool = False


@dataclass
class SourceQuote:
    name: str
    status: str
    price: float | None = None
    gap_pct: float | None = None
    detail: str = ""
    url: str = ""


@dataclass
class Bundle:
    ticker: str
    name: str
    sector: str
    price: float | None
    post_price: float | None
    bars: list[Bar]
    indicators: Indicators
    news: list[NewsItem]
    options: OptionsSnap
    macro: MacroSnap
    completeness: float
    missing: list[str]
    source: str
    source_note: str
    quotes: list[SourceQuote] = field(default_factory=list)


@dataclass
class ZhugeView:
    score: int
    regime: str
    narrative: str
    sector_impact: str


@dataclass
class ButcherView:
    score: int
    phase: str
    credibility: str
    narrative: str


@dataclass
class Plan:
    action: str
    tech_summary: str
    composite: float
    tech_score: int
    entry_low: float | None
    entry_high: float | None
    stop: float | None
    stop_pct: float | None
    target1: float | None
    target2: float | None
    position_pct: float
    horizon: str
    rationale: str


@dataclass
class DebateView:
    bull: list[str]
    bear: list[str]
    bull_weight: float
    bear_weight: float
    confidence: int
    narrative: str


@dataclass
class Gate:
    rule: str
    status: str
    detail: str


@dataclass
class Report:
    ticker: str
    analyzed_at: str
    name: str
    sector: str
    price: float | None
    source: str
    source_note: str
    macro_score: int
    regime: str
    flow_score: int
    phase: str
    credibility: str
    tech_summary: str
    bull: list[str]
    bear: list[str]
    confidence: int
    action: str
    action_raw: str
    entry: str
    stop: str
    targets: str
    position: str
    horizon: str
    risks: list[str]
    gates: list[Gate]
    markdown: str
    logs: list[str]
    spark: list[float]
    completeness: float
    missing: list[str]
    zhuge_text: str
    sector_impact: str
    butcher_text: str
    lone_text: str
    judge_text: str
    indicators: dict[str, float | None]
    quotes: list[SourceQuote] = field(default_factory=list)
    levels: dict[str, float | None] = field(default_factory=dict)
