from __future__ import annotations

from ai_trading_team.models import Bar, Indicators


def sma(values: list[float], n: int) -> float | None:
    if len(values) < n or n <= 0:
        return None
    window = values[-n:]
    return sum(window) / n


def ema_series(values: list[float], n: int) -> list[float | None]:
    if len(values) < n:
        return [None] * len(values)
    k = 2 / (n + 1)
    seed = sum(values[:n]) / n
    out: list[float | None] = [None] * (n - 1) + [seed]
    prev = seed
    for value in values[n:]:
        prev = value * k + prev * (1 - k)
        out.append(prev)
    return out


def rsi_wilder(closes: list[float], n: int = 14) -> float | None:
    if len(closes) < n + 1:
        return None
    gains: list[float] = []
    losses: list[float] = []
    for i in range(1, len(closes)):
        delta = closes[i] - closes[i - 1]
        gains.append(max(delta, 0.0))
        losses.append(max(-delta, 0.0))
    avg_gain = sum(gains[:n]) / n
    avg_loss = sum(losses[:n]) / n
    for i in range(n, len(gains)):
        avg_gain = (avg_gain * (n - 1) + gains[i]) / n
        avg_loss = (avg_loss * (n - 1) + losses[i]) / n
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def macd_parts(closes: list[float]) -> tuple[float | None, float | None, float | None]:
    if len(closes) < 35:
        return None, None, None
    ema12 = ema_series(closes, 12)
    ema26 = ema_series(closes, 26)
    macd_line: list[float] = []
    for fast, slow in zip(ema12, ema26):
        if fast is None or slow is None:
            continue
        macd_line.append(fast - slow)
    if len(macd_line) < 9:
        return None, None, None
    signal_series = ema_series(macd_line, 9)
    signal = signal_series[-1]
    line = macd_line[-1]
    if signal is None:
        return None, None, None
    return line, signal, line - signal


def atr_wilder(bars: list[Bar], n: int = 14) -> float | None:
    if len(bars) < n + 1:
        return None
    trs: list[float] = []
    for i in range(1, len(bars)):
        high = bars[i].high
        low = bars[i].low
        prev = bars[i - 1].close
        trs.append(max(high - low, abs(high - prev), abs(low - prev)))
    atr = sum(trs[:n]) / n
    for tr in trs[n:]:
        atr = (atr * (n - 1) + tr) / n
    return atr


def compute_indicators(bars: list[Bar]) -> Indicators:
    closes = [bar.close for bar in bars]
    macd, signal, hist = macd_parts(closes)
    return Indicators(
        ma20=sma(closes, 20),
        ma50=sma(closes, 50),
        ma200=sma(closes, 200),
        rsi=rsi_wilder(closes),
        macd=macd,
        macd_signal=signal,
        macd_hist=hist,
        atr=atr_wilder(bars),
    )
