"""Offline checks for the TradingView screener auto-detection in tv_analysis."""

import pytest

pytest.importorskip("tradingview_ta")

from mcp_server.tv_analysis import _detect_screeners


@pytest.mark.parametrize("ticker", ["BTCUSD", "ETHBTC", "LTCBTC", "XNOBTC", "XNOUSDT", "xnobtc"])
def test_crypto_pairs_try_the_crypto_screener_first(ticker):
    assert _detect_screeners(ticker)[0] == "crypto"


@pytest.mark.parametrize("ticker,expected", [
    ("EURUSD", "cfd"),
    ("XAUUSD", "cfd"),
    ("GC1!", "cfd"),
    ("GC=F", "america"),
    ("NVDA", "america"),
])
def test_non_crypto_tickers_keep_their_screener(ticker, expected):
    assert _detect_screeners(ticker)[0] == expected
