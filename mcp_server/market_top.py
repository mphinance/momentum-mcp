"""
Market Top Detector — O'Neil Distribution Days + Leading Stock Deterioration.

Detects when the market is topping out using:
1. Distribution day counting on major indices
2. Leading stock breakdown detection
3. Defensive sector rotation signal
"""
from __future__ import annotations
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any
import pandas as pd

from mcp_server.cache import smart_cache
from mcp_server.schema import SignalResult
from mcp_server.data import get_historical_data
from mcp_server.universe import participation
from mcp_server.tradermatrix import get_sector_flow

logger = logging.getLogger(__name__)

@smart_cache(open_ttl=1800, closed_ttl=3600)
async def detect_market_top() -> SignalResult:
    """Detect market topping signals using distribution days and leadership trends."""
    try:
        indices = ["SPY", "QQQ", "IWM"]
        index_data = {}
        
        # 1. Fetch index data
        for ticker in indices:
            try:
                records = await get_historical_data(ticker, period="3mo", interval="1d")
                df = pd.DataFrame(records)
                # Map keys to lowercase for consistency
                df.columns = [c.lower() for c in df.columns]
                for col in ["close", "high", "low", "volume"]:
                    df[col] = pd.to_numeric(df[col], errors="coerce")
                index_data[ticker] = df
            except Exception as e:
                logger.warning(f"Could not fetch data for {ticker}: {e}")

        if not index_data:
            return SignalResult.error_msg("Could not fetch index data for market top detection.")

        # 2. Distribution Day Count (last 25 sessions)
        dist_days = {}
        stalling_days = {}
        
        for ticker, df in index_data.items():
            df_recent = df.iloc[-26:] # Need 26 to get 25 diffs
            count = 0
            stall_count = 0
            
            for i in range(1, len(df_recent)):
                curr = df_recent.iloc[i]
                prev = df_recent.iloc[i-1]
                
                if pd.isna(curr["close"]) or pd.isna(prev["close"]): continue
                
                price_change = (curr["close"] - prev["close"]) / prev["close"]
                
                # Distribution day: price down >= 0.2% on higher volume than prior day
                if price_change <= -0.002 and curr["volume"] > prev["volume"]:
                    count += 1
                
                # Stalling day: Price up but closes in lower half of range on heavy volume
                price_range = curr["high"] - curr["low"]
                if price_change > 0 and price_range > 0:
                    if (curr["close"] - curr["low"]) < 0.5 * price_range and curr["volume"] > prev["volume"]:
                        stall_count += 1
            
            dist_days[ticker] = count
            stalling_days[ticker] = stall_count

        # 4. Leading Stock Health: large caps in a bullish EMA stack (8>21>34>55),
        # out of the fixed universe in mcp_server/universe.py (~100 names).
        current_leaders = None
        universe_size = None
        try:
            p = await participation()
            universe_size = p["universe_size"] or None
            if universe_size:
                current_leaders = p["bullish_ema_stack"]
        except Exception as e:
            logger.warning(f"Leader count failed: {e}")

        # Declining leadership often precedes market tops. Thresholds are on a
        # per-100 basis; unmeasured leadership scores 0, never a guessed value.
        deterioration_score = 0
        if current_leaders is not None:
            per_100 = current_leaders * 100 / universe_size
            if per_100 < 20:
                deterioration_score = 25
            elif per_100 < 35:
                deterioration_score = 10

        # 5. Defensive Rotation (from sector flow)
        rotation_score = 0
        try:
            sector_res = await get_sector_flow(window="1d")
            if sector_res.status == "success":
                # Compare defensive sectors (Utilities, Staples, Health) vs Aggressive
                defensive_sectors = {"Utilities", "Consumer Staples", "Healthcare"}
                aggressive_sectors = {"Technology", "Consumer Discretionary", "Financials"}
                
                def_sent = 0
                agg_sent = 0
                for item in sector_res.data:
                    sector = item.get("sector")
                    sentiment = item.get("sentiment_score", 0)
                    if sector in defensive_sectors: def_sent += sentiment
                    if sector in aggressive_sectors: agg_sent += sentiment
                
                if def_sent > agg_sent and def_sent > 0:
                    rotation_score = 20
        except Exception:
            pass

        # 6. Composite Score (0-100)
        # Max distribution count across indices
        max_dist = max(dist_days.values()) if dist_days else 0
        dist_score = 0
        if max_dist >= 6: dist_score = 40
        elif max_dist == 5: dist_score = 30
        elif max_dist == 4: dist_score = 20
        
        max_stall = max(stalling_days.values()) if stalling_days else 0
        stall_score = min(15, max_stall * 3)
        
        total_score = dist_score + stall_score + deterioration_score + rotation_score
        
        # 7. Verdict
        if total_score >= 76: verdict = "DANGER"
        elif total_score >= 51: verdict = "DISTRIBUTION"
        elif total_score >= 26: verdict = "CAUTION"
        else: verdict = "HEALTHY"
        
        summary_parts = [
            f"Market Top Detection: {verdict} (Score: {total_score}/100)",
            f"Max Dist Days: {max_dist} (last 25 sessions)",
            f"Leadership: {current_leaders}/{universe_size} large caps in a bullish EMA stack" if current_leaders is not None else "Leadership: unavailable"
        ]
        if rotation_score > 0:
            summary_parts.append("⚠️ Defensive sector rotation detected in options flow.")

        return SignalResult.success({
            "score": total_score,
            "verdict": verdict,
            "distribution_days": dist_days,
            "stalling_days": stalling_days,
            "leader_count_now": current_leaders,
            "leader_universe_size": universe_size,
            "defensive_rotation_detected": rotation_score > 0,
            "summary": " | ".join(summary_parts)
        })

    except Exception as e:
        logger.error(f"Market top detection failed: {e}")
        return SignalResult.error_msg(str(e))
