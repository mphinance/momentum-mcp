"""Technical indicators in plain pandas: the subset momentum-mcp uses.

Replaces `pandas-ta`, whose GitHub repo is gone and whose PyPI project is down
to two 0.4.x betas that hard-pin an old numba. Every function here follows the
textbook definition (Wilder smoothing for RSI/ATR/ADX, SMA-seeded EMA) and is
checked against pandas-ta 0.4.71b0's output in tests/test_indicators.py.

Multi-column results come back with NAMED columns. Callers index them by name,
never by position: pandas-ta 0.4 inserted ADXR as column 1 of `adx()`, and the
positional reads in technicals.py / backtest.py silently turned into the wrong
series (the same thing had already happened with MACD's histogram vs signal).
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def sma(s: pd.Series, length: int) -> pd.Series:
    return s.rolling(length, min_periods=length).mean()


def ema(s: pd.Series, length: int) -> pd.Series:
    """EMA seeded with the SMA of the first `length` values (pandas-ta's default)."""
    s = s.astype(float)
    out = pd.Series(np.nan, index=s.index, dtype=float)
    valid = s.dropna()
    if len(valid) < length:
        return out
    seeded = valid.copy()
    seeded.iloc[: length - 1] = np.nan
    seeded.iloc[length - 1] = valid.iloc[:length].mean()
    out.loc[seeded.index] = seeded.ewm(span=length, adjust=False, ignore_na=True).mean()
    out.loc[valid.index[: length - 1]] = np.nan
    return out


def rma(s: pd.Series, length: int) -> pd.Series:
    """Wilder's moving average (alpha = 1/length)."""
    return s.astype(float).ewm(alpha=1.0 / length, adjust=False, min_periods=length).mean()


def rsi(close: pd.Series, length: int = 14) -> pd.Series:
    delta = close.astype(float).diff()
    gain = rma(delta.clip(lower=0), length)
    loss = rma((-delta).clip(lower=0), length)
    return 100.0 * gain / (gain + loss)


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
    line = ema(close, fast) - ema(close, slow)
    sig = ema(line, signal)
    return pd.DataFrame({"macd": line, "signal": sig, "histogram": line - sig})


def true_range(high: pd.Series, low: pd.Series, close: pd.Series) -> pd.Series:
    prev = close.shift(1)
    tr = pd.concat([high - low, (high - prev).abs(), (low - prev).abs()], axis=1).max(axis=1)
    tr.iloc[0] = np.nan
    return tr


def atr(high: pd.Series, low: pd.Series, close: pd.Series, length: int = 14) -> pd.Series:
    return rma(true_range(high, low, close), length)


def adx(high: pd.Series, low: pd.Series, close: pd.Series, length: int = 14) -> pd.DataFrame:
    up = high.diff()
    dn = -low.diff()
    plus_dm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=high.index)
    minus_dm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=high.index)
    atr_ = atr(high, low, close, length)
    plus_di = 100.0 * rma(plus_dm, length) / atr_
    minus_di = 100.0 * rma(minus_dm, length) / atr_
    dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di)
    return pd.DataFrame({"adx": rma(dx, length), "plus_di": plus_di, "minus_di": minus_di})


def willr(high: pd.Series, low: pd.Series, close: pd.Series, length: int = 14) -> pd.Series:
    hh = high.rolling(length, min_periods=length).max()
    ll = low.rolling(length, min_periods=length).min()
    return 100.0 * (close - hh) / (hh - ll)


def stoch(high: pd.Series, low: pd.Series, close: pd.Series,
          k: int = 14, d: int = 3, smooth_k: int = 3) -> pd.DataFrame:
    hh = high.rolling(k, min_periods=k).max()
    ll = low.rolling(k, min_periods=k).min()
    raw = 100.0 * (close - ll) / (hh - ll)
    k_line = sma(raw, smooth_k)
    return pd.DataFrame({"k": k_line, "d": sma(k_line, d)})


def bbands(close: pd.Series, length: int = 20, std: float = 2.0) -> pd.DataFrame:
    mid = sma(close, length)
    dev = close.rolling(length, min_periods=length).std(ddof=1)  # pandas-ta parity (sample std)
    return pd.DataFrame({"lower": mid - std * dev, "mid": mid, "upper": mid + std * dev})


def cci(high: pd.Series, low: pd.Series, close: pd.Series, length: int = 20) -> pd.Series:
    tp = (high + low + close) / 3.0
    mean = sma(tp, length)
    mad = tp.rolling(length, min_periods=length).apply(
        lambda w: np.mean(np.abs(w - w.mean())), raw=True
    )
    return (tp - mean) / (0.015 * mad)
