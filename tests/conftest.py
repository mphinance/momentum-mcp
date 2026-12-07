"""Pytest config for momentum-mcp.

Registers the `live` marker for tests that need the network (yfinance, SEC
EDGAR, TickerTrace).

Run offline:  python -m pytest tests/ -q -m "not live"
Run all:      python -m pytest tests/ -q
"""


def pytest_configure(config):
    config.addinivalue_line("markers", "live: needs the network (yfinance, SEC EDGAR, TickerTrace)")
