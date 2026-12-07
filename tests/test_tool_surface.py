"""What the server exposes. Each case imports it in a fresh interpreter,
because TRADERMATRIX_API_URL is read once at import time."""

import json
import os
import subprocess
import sys

import pytest

_LIST = (
    "import asyncio, json, mcp_server.server as s;"
    "print(json.dumps(sorted(t.name for t in asyncio.run(s.mcp.list_tools()))))"
)
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _tools(extra: dict) -> set[str]:
    env = {k: v for k, v in os.environ.items() if k != "TRADERMATRIX_API_URL"}
    env.update(extra)
    out = subprocess.run([sys.executable, "-c", _LIST], env=env, cwd=_ROOT,
                         capture_output=True, text=True, check=True)
    return set(json.loads(out.stdout.strip().splitlines()[-1]))


@pytest.fixture(scope="module")
def default_tools():
    return _tools({})


def test_no_tradingview_tools(default_tools):
    assert not {t for t in default_tools if t.startswith("scan_")}
    assert not {"run_stock_screen", "run_custom_screen", "get_tv_analysis"} & default_tools


def test_tradermatrix_rest_tools_need_api_url(default_tools):
    assert not {"get_unusual_activity", "get_gex_overview", "get_market_pulse"} & default_tools
    assert {"get_unusual_activity", "get_gex_overview"} <= _tools({"TRADERMATRIX_API_URL": "https://example.invalid"})


def test_credential_free_core(default_tools):
    assert {"analyze_technicals", "get_sec_filings", "etf_briefing", "find_best_to_sell",
            "backtest_strategy", "analyze_breadth", "screen_pead"} <= default_tools
