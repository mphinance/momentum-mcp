"""
Market Breadth Analyzer — Quantitative breadth health scoring.
Uses ETF ratios, VIX term structure and a fixed large-cap universe
(mcp_server/universe.py) to measure market participation.
"""
from __future__ import annotations
import asyncio
import logging
import pandas as pd
from typing import Any
from mcp_server.schema import SignalResult
from mcp_server.data import get_historical_data
from mcp_server.universe import participation

logger = logging.getLogger(__name__)

async def analyze_breadth() -> SignalResult:
    """Compute a 100-point market breadth health score."""
    try:
        # 1. RSP vs SPY (20 pts)
        # 2. IWM vs SPY (20 pts)
        # 3. New Highs vs New Lows (20 pts)
        # 4. % of SPY above 50d MA (20 pts)
        # 5. VIX Term Structure (20 pts)
        
        async def _get_ratio_trend(a: str, b: str):
            try:
                data_a = await get_historical_data(a, period="3mo", interval="1d")
                data_b = await get_historical_data(b, period="3mo", interval="1d")
                if not data_a or not data_b: return 10
                df_a = pd.DataFrame(data_a)
                df_b = pd.DataFrame(data_b)
                # Align on last session
                curr_a = float(df_a['close'].iloc[-1])
                curr_b = float(df_b['close'].iloc[-1])
                # 1 month ago
                idx = -21 if len(df_a) >= 21 else 0
                prev_a = float(df_a['close'].iloc[idx])
                prev_b = float(df_b['close'].iloc[idx])
                
                curr_ratio = curr_a / curr_b
                prev_ratio = prev_a / prev_b
                if curr_ratio > prev_ratio * 1.01: return 20
                if curr_ratio < prev_ratio * 0.99: return 0
                return 10
            except Exception as e:
                logger.debug(f"Ratio trend failed for {a}/{b}: {e}")
                return 10

        async def _participation_scores():
            """(new-highs-vs-lows score, % above 50d score, raw stats); None when unavailable."""
            try:
                p = await participation()
            except Exception as e:
                logger.warning(f"Universe participation failed: {e}")
                return None, None, None
            if not p.get("universe_size"):
                return None, None, None
            hi, lo = p["near_52w_high"], p["near_52w_low"]
            if hi > lo * 2: nh = 20
            elif hi > lo: nh = 15
            elif lo > hi * 2: nh = 0
            elif lo > hi: nh = 5
            else: nh = 10
            pct = p["pct_above_50d"]
            if pct >= 80: a50 = 20
            elif pct >= 60: a50 = 16
            elif pct >= 40: a50 = 12
            elif pct >= 20: a50 = 6
            else: a50 = 2
            stats = {k: p[k] for k in ("universe_size", "pct_above_50d", "near_52w_high", "near_52w_low",
                                        "bullish_ema_stack", "bearish_ema_stack")}
            return nh, a50, stats

        async def _get_vix_term():
            try:
                # VIX vs VIX3M (Contango = Healthy, Backwardation = Stress)
                vix_recs = await get_historical_data("^VIX", period="5d")
                vix3m_recs = await get_historical_data("^VIX3M", period="5d")
                if not vix_recs or not vix3m_recs: return 10
                
                vix_curr = float(vix_recs[-1]['close'])
                vix3m_curr = float(vix3m_recs[-1]['close'])
                
                # If VIX3M > VIX, markets are calm (contango)
                if vix3m_curr > vix_curr * 1.05: return 20
                if vix3m_curr > vix_curr: return 15
                if vix_curr > vix3m_curr * 1.1: return 0 # Deep backwardation
                return 5
            except Exception as e:
                logger.debug(f"VIX term failed: {e}")
                return 10

        results = await asyncio.gather(
            _get_ratio_trend("RSP", "SPY"),
            _get_ratio_trend("IWM", "SPY"),
            _participation_scores(),
            _get_vix_term()
        )
        nh_score, a50_score, part_stats = results[2]
        results = [results[0], results[1], nh_score, a50_score, results[3]]
        # A component we could not measure is left out and the rest rescaled,
        # rather than scored as a made-up "neutral" 10.
        measured = [r for r in results if r is not None]
        score = round(sum(measured) * 100 / (20 * len(measured))) if measured else 0
        score = min(100, max(0, score))
        
        verdict = "Neutral"
        if score >= 80: verdict = "Healthy"
        elif score >= 60: verdict = "Adequate"
        elif score >= 40: verdict = "Weakening"
        elif score >= 20: verdict = "Poor"
        else: verdict = "Severe Stress"
        
        return SignalResult.success({
            "score": score,
            "verdict": verdict,
            "components": {
                "rsp_vs_spy_trend": "Bullish" if results[0] == 20 else "Bearish" if results[0] == 0 else "Neutral",
                "iwm_vs_spy_trend": "Bullish" if results[1] == 20 else "Bearish" if results[1] == 0 else "Neutral",
                "nh_nl_score": results[2],
                "above_50d_score": results[3],
                "vix_term_score": results[4]
            },
            "participation": part_stats,
            "components_unavailable": [n for n, r in zip(
                ["rsp_vs_spy", "iwm_vs_spy", "nh_nl", "above_50d", "vix_term"], results) if r is None],
            "summary": f"Market Breadth Health: {verdict} ({score}/100)."
        })

    except Exception as e:
        logger.error(f"Breadth analysis failed: {e}")
        return SignalResult.error_msg(str(e))
