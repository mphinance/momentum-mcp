"""A fixed large-cap universe and the participation stats computed from it.

The source of "how many stocks are participating" for breadth, market-top and
the screeners' default candidate lists. It replaced a third-party market
scanner whose silent fallbacks (a "neutral" 10 points, "40 healthy leaders")
let those scores report invented components whenever the scan failed.

The universe is a fixed sample, not the whole market: ~100 of the largest,
most liquid US names spread across all 11 GICS sectors. Stats from it describe
large-cap participation, and the output says so (`universe_size`) instead of
pretending to be an exchange-wide count.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import pandas as pd
import yfinance as yf

from mcp_server.cache import smart_cache

logger = logging.getLogger(__name__)

LARGE_CAPS: tuple[str, ...] = (
    # Technology
    "AAPL", "MSFT", "NVDA", "AVGO", "ORCL", "CRM", "AMD", "ADBE", "CSCO", "ACN",
    "INTU", "QCOM", "TXN", "IBM", "NOW", "AMAT", "MU", "PANW", "LRCX", "ADI",
    # Communication services
    "GOOGL", "META", "NFLX", "TMUS", "DIS", "VZ", "T", "CMCSA",
    # Consumer discretionary
    "AMZN", "TSLA", "HD", "MCD", "LOW", "BKNG", "TJX", "NKE", "SBUX", "CMG",
    # Consumer staples
    "WMT", "COST", "PG", "KO", "PEP", "PM", "MDLZ", "CL", "MO",
    # Health care
    "LLY", "UNH", "JNJ", "ABBV", "MRK", "TMO", "ABT", "ISRG", "AMGN", "PFE",
    "DHR", "VRTX", "GILD", "BSX",
    # Financials
    "JPM", "V", "MA", "BAC", "WFC", "GS", "MS", "AXP", "BLK", "SCHW",
    "C", "SPGI", "PGR", "CB",
    # Industrials
    "GE", "CAT", "RTX", "HON", "UNP", "BA", "DE", "LMT", "UPS", "ETN",
    # Energy
    "XOM", "CVX", "COP", "EOG", "SLB", "OXY",
    # Utilities
    "NEE", "SO", "DUK", "CEG",
    # Real estate
    "PLD", "AMT", "EQIX", "WELL",
    # Materials
    "LIN", "SHW", "APD", "FCX",
)


def _download(tickers: tuple[str, ...], period: str) -> dict[str, pd.DataFrame]:
    raw = yf.download(
        list(tickers), period=period, interval="1d", group_by="ticker",
        auto_adjust=True, threads=True, progress=False,
    )
    out: dict[str, pd.DataFrame] = {}
    for t in tickers:
        try:
            df = raw[t].dropna(how="all")
        except KeyError:
            continue
        if len(df) >= 60:
            out[t] = df
    return out


@smart_cache(open_ttl=900, closed_ttl=3600)
async def participation(period: str = "1y") -> dict[str, Any]:
    """Per-name trend state across LARGE_CAPS, plus the aggregate counts."""
    frames = await asyncio.to_thread(_download, LARGE_CAPS, period)
    names: list[dict[str, Any]] = []
    for t, df in frames.items():
        close = df["Close"].astype(float)
        last = float(close.iloc[-1])
        sma50 = float(close.rolling(50).mean().iloc[-1])
        emas = [float(close.ewm(span=n, adjust=False).mean().iloc[-1]) for n in (8, 21, 34, 55)]
        hi = float(df["High"].astype(float).max())
        lo = float(df["Low"].astype(float).min())
        ret_63 = float(last / close.iloc[-64] - 1) if len(close) > 64 else None
        names.append({
            "ticker": t,
            "close": round(last, 2),
            "above_50d": last > sma50,
            "bullish_ema_stack": emas[0] > emas[1] > emas[2] > emas[3],
            "bearish_ema_stack": emas[0] < emas[1] < emas[2] < emas[3],
            "near_high": last >= 0.95 * hi,
            "near_low": last <= 1.05 * lo,
            "return_3m": round(ret_63, 4) if ret_63 is not None else None,
        })
    n = len(names)

    def count(key: str) -> int:
        return sum(1 for x in names if x[key])

    return {
        "universe_size": n,
        "universe": "fixed large-cap sample (mcp_server/universe.py)",
        "above_50d": count("above_50d"),
        "pct_above_50d": round(100 * count("above_50d") / n, 1) if n else None,
        "bullish_ema_stack": count("bullish_ema_stack"),
        "bearish_ema_stack": count("bearish_ema_stack"),
        "near_52w_high": count("near_high"),
        "near_52w_low": count("near_low"),
        "names": names,
    }


async def default_candidates(limit: int = 10) -> list[str]:
    """Default scan list for screeners called without tickers: the strongest
    bullish-EMA-stack names in the universe by 3-month return."""
    try:
        p = await participation()
        ranked = sorted(
            (x for x in p["names"] if x["bullish_ema_stack"] and x["return_3m"] is not None),
            key=lambda x: x["return_3m"], reverse=True,
        )
        picks = [x["ticker"] for x in ranked[:limit]]
        if picks:
            return picks
    except Exception as exc:  # noqa: BLE001
        logger.warning("universe participation failed, using head of universe: %s", exc)
    return list(LARGE_CAPS[:limit])


def _last_earnings_date(ticker: str):
    try:
        df = yf.Ticker(ticker).get_earnings_dates(limit=6)
    except Exception:  # noqa: BLE001
        return None
    if df is None or df.empty:
        return None
    now = pd.Timestamp.now(tz=df.index.tz)
    past = df.index[df.index <= now]
    return past.max() if len(past) else None


@smart_cache(open_ttl=3600, closed_ttl=6 * 3600)
async def recent_earnings(lookback_days: int = 10) -> list[str]:
    """Universe names that reported within the last `lookback_days` calendar days."""
    sem = asyncio.Semaphore(8)

    async def one(t: str):
        async with sem:
            return t, await asyncio.to_thread(_last_earnings_date, t)

    pairs = await asyncio.gather(*(one(t) for t in LARGE_CAPS))
    cutoff = pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=lookback_days)
    return [t for t, d in pairs if d is not None and d.tz_convert("UTC") >= cutoff]
