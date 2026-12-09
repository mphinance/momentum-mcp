<p align="center">
  <h1 align="center">⚡ momentum-mcp</h1>
  <p align="center">
    <strong>Give your AI agent a Bloomberg terminal.</strong>
    <br/>
    A Model Context Protocol server for quantitative trading analysis.
  </p>
</p>

<p align="center">
  <a href="https://github.com/mphinance/momentum-mcp/stargazers"><img src="https://img.shields.io/github/stars/mphinance/momentum-mcp?style=for-the-badge&color=00e5ff" alt="Stars"></a>
  <a href="#tools"><img src="https://img.shields.io/badge/MCP_Tools-60-ff007f?style=for-the-badge" alt="60 Tools"></a>
  <a href="#connect-your-client"><img src="https://img.shields.io/badge/Works_With-Claude_%7C_Cursor_%7C_Windsurf-8a2be2?style=for-the-badge" alt="Works with Claude, Cursor, Windsurf"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-39ff14?style=for-the-badge" alt="Apache-2.0 License"></a>
</p>

<p align="center">
  <a href="#tools">Tools</a> •
  <a href="#quickstart">Quickstart</a> •
  <a href="#connect-your-client">Connect Your Client</a> •
  <a href="#tech-stack">Tech Stack</a> •
  <a href="#license">License</a>
</p>

---

> This toolkit shares its lineage with [Vesper](https://github.com/mphinance/trading-agent), a
> LangGraph trading agent for Webull — its `mcp_server/` is a separate, credential-heavier
> superset (adds a live-account owner mode and, eventually, an order path). This repo stays the
> standalone version: point any MCP host at it, no broker anywhere near it. It's also part of the
> [mphinance AI trading stack](https://github.com/mphinance/alpha-skills) — if you want packaged
> Claude/Gemini Skills (screeners, regime detection, backtesting playbooks) that can call these
> tools instead of a paid API, see [alpha-skills](https://github.com/mphinance/alpha-skills); if
> you want to act on what these tools tell you, see
> [awesome-broker-mcp](https://github.com/mphinance/awesome-broker-mcp) for which broker an AI
> can actually trade through.

## Changelog

**December 7, 2026 — Dependency Sweep: TradingView Out, Dead Packages Replaced**
- **All TradingView tools removed** (`scan_*`, `run_stock_screen`, `run_custom_screen`,
  `get_tv_analysis`). TradingView sent a cease-and-desist over scraping its scanner to
  `tvscreener` on 2026-11-30, and `tradingview-screener` vanished from PyPI and GitHub two days
  later, so a fresh install of this repo no longer even resolved. `tradingview-ta` is archived.
  This server does not scrape TradingView, and won't again.
- **`pandas-ta` replaced** by `mcp_server/indicators.py`, plain pandas. Its GitHub repo is gone
  and PyPI holds two betas that hard-pin an old numba; numba is gone with it. Values match
  pandas-ta 0.4.71b0 to six decimals (`tests/test_indicators.py`), except CCI, where pandas-ta
  returned values like −2953 and ours follows the textbook formula.
- **Fixed: MACD signal and histogram were swapped**, and **+DI / −DI were wrong**, in
  `analyze_technicals` and the backtester. Both read pandas-ta's columns by position, and the
  positions weren't what the code assumed (pandas-ta 0.4 also inserted ADXR as column 1). The
  new indicators return named columns.
- **Breadth, market-top, VCP, CANSLIM and `sweep_setups`** now measure participation from a fixed
  ~100-name large-cap universe (`mcp_server/universe.py`) instead of the scanner. Breadth and
  market-top used to score a failed scan as "neutral 10 points" / "40 healthy leaders"; an
  unmeasured component is now left out and reported, never invented.
- **Alpha Card fixed.** It called `.get()` on a pydantic result, so its technicals panel never
  rendered. Its consensus block is now voted from our own indicators.
- **`screen_pead`** works without a TraderMatrix login: it finds recent reporters in the
  large-cap universe from yfinance earnings dates.
- **Fixed:** `walk_forward_test` defaulted to an invalid `period="3y"`; `search_knowledge`
  returned a list where fastmcp 4 requires a dict; `python-dotenv` and `six` were imported but
  never declared.
- **Transport now defaults to stdio**, which is what every client config below launches. It used
  to default to SSE on :8401, so those configs hung. The `Dockerfile` (new) sets SSE.
- **TraderMatrix REST tools register only when `TRADERMATRIX_API_URL` is set.** They log in as
  one account, which on a shared endpoint would hand that account's data to every caller.
- Runs on fastmcp 4.2, pandas 3.1, yfinance 1.8. The "30 requests/minute" rate limit the docs
  described never existed in the code; rate-limit at your proxy.

**October 21, 2026 — SCANLINE Merged In** *(removed 2026-12-07, see above)*
- **28 new tools, 4 prompts, 3 resources, all `scan_`-prefixed and credential-free:** the
  full TradingView screen engine from [mphinance/scanline](https://github.com/mphinance/scanline)
  now lives in `mcp_server/scanline/`. Six markets (stocks, crypto, forex, futures, bonds,
  CFDs), the 1000+ field universe with `scan_search_fields` to discover it, cross-field
  filters (`SMA50 crosses_above SMA200`), sandboxed computed columns, cross-sectional stats,
  factor scoring, 47 preset scans, a multi-timeframe `scan_analyze`, and a dozen market studies
  (breadth, sector rotation, gap scanner, earnings radar, dividend quality). OTC shells are
  excluded by default on `america`; pass `include_otc=True` to lift it.
- First test suite in the repo: `python -m pytest tests/ -q -m "not live"` runs offline and
  covers the analytics math, the presets, the OTC guard, the market-study reducers and the
  tool registration.
- `tradingview-screener` was already a dependency, so nothing new to install.
- **Fixed a fresh install that did not start.** `server.py` imported `mcp.server.fastmcp.FastMCP`,
  the mcp 1.x SDK's copy of FastMCP, while `requirements.txt` asks for `fastmcp>=3.0`, which now
  pulls mcp 2.x where that module is gone. The server is on the standalone `fastmcp` package it
  declares; `MCP_TRANSPORT`, `MCP_HOST`, `MCP_PORT` and `MCP_SSE_PATH` behave as before.

**September 13, 2026 — SEC EDGAR + TickerTrace, and a Docs Catch-Up**
- **21 new tools, both credential-free:** `get_sec_filings`, `get_sec_financials`,
  `get_shares_outstanding`, `get_stakes_held` (SEC EDGAR — no API key, just a `SEC_USER_AGENT`
  contact string) and 17 `etf_*` tools (TickerTrace — daily institutional ETF holdings across 71
  funds, deliberately open with no key at all). Neither needs a TraderMatrix subscription.
- Tools table and Claude Desktop instructions were still describing 6-35 tools; corrected to the
  actual 73 now registered in `mcp_server/server.py`, grouped by category.
- Fixed a License section that said MIT while the committed `LICENSE` file is Apache-2.0 — the
  README now matches the file.

**April 26, 2026 — The "Constellation" Update**
- **Massive 35-Tool Expansion:** Merged in the complete Phase 2 toolset from the internal workspace.
- **Options (VoPR™ Engine):** Added `analyze_options_setup`, `find_best_to_sell`, `find_best_to_buy`, and `sweep_setups` for intelligent options grading.
- **Institutional Flow:** Native TraderMatrix integration for real-time unusual activity, Gamma Exposure (GEX), and sector rotation.
- **Backtesting Suite:** 6 technical presets with walk-forward validation and multi-ticker sweeping via `backtest_strategy` and `sweep_strategy`.
- **Macro & Environment:** Added `detect_macro_regime`, `analyze_breadth`, `detect_bubble_risk`, and `get_market_environment`.
- **Knowledge Base:** Added `search_knowledge` RAG tool to search across 139 trading books.

## What Is This?

**momentum-mcp** turns any MCP-compatible AI assistant into a quantitative trading analyst. Your agent gets 60 tools to:

- 📊 **Pull clean OHLCV data and fundamentals** for any ticker, any timeframe
- 📈 **Compute technical indicators** — EMA stack, RSI, MACD, ADX/DI, ATR, Stochastic, Bollinger, CCI, Williams %R — with plain-English interpretation
- 🎯 **Grade options setups** with the VoPR™ engine — vol surface, Black-Scholes, best contract to sell or buy
- 🧪 **Backtest** preset strategies with walk-forward validation
- 🌡️ **Read the market regime** — breadth, distribution days, follow-through days, macro ratios, themes, bubble risk
- 🏛️ **Read primary sources** — SEC EDGAR filings, XBRL financials, 13D/13G stakes
- 🏦 **Track institutional ETF holdings** across 71 funds, daily
- 🕯️ **Generate candlestick charts** — dark-themed, stacked EMAs (8/21/34/55/89), volume panel
- 📰 **Aggregate news** and extract full article text

Data comes from yfinance, SEC EDGAR and TickerTrace. No API keys are required.

### Example Chart Output

`generate_chart("NVDA", period="6mo")` → candlestick + volume + stacked EMAs:

![NVDA 6-month chart with EMA overlays](docs/chart_example.png)

## Tools

60 tools, plus 10 optional TraderMatrix flow tools:

| Group | Tools |
|---|---|
| **Data** | `get_historical_data`, `get_fundamentals` |
| **Technicals & Charts** | `analyze_technicals`, `generate_chart`, `generate_alpha_card` |
| **Options — VoPR™ Engine** | `analyze_options_setup`, `find_best_to_sell`, `find_best_to_buy`, `sweep_setups`, `calculate_position_size` |
| **Pattern Screeners** | `screen_vcp`, `screen_pead`, `screen_canslim`, `analyze_pair` |
| **Market Structure & Regime** | `detect_market_top`, `detect_ftd`, `get_exposure_recommendation`, `get_market_environment`, `detect_macro_regime`, `analyze_breadth`, `analyze_uptrend_participation`, `detect_themes`, `analyze_recent_gap`, `detect_bubble_risk`, `get_momentum_pulse`, `get_alpha_signals` |
| **Scenario & Modeling** | `analyze_scenario`, `model_price_distribution` |
| **Backtesting** | `backtest_strategy`, `save_strategy`, `list_strategies`, `get_learned_patterns`, `sweep_strategy`, `walk_forward_test` |
| **Knowledge & Journal** | `search_knowledge`, `log_conviction`, `get_track_record` |
| **News** | `fetch_ticker_news`, `extract_article_text` |
| **SEC EDGAR** | `get_sec_filings`, `get_sec_financials`, `get_shares_outstanding`, `get_stakes_held` |
| **Institutional ETF Flow** | `etf_briefing`, `etf_signals`, `etf_institutional_flow`, `etf_institutional_trend`, `etf_holdings_changes`, `etf_divergences`, `etf_layering_patterns`, `etf_sector_flow`, `etf_stock_activity`, `etf_fund_detail`, `etf_list_funds`, `etf_list_tickers`, `etf_income_overview`, `etf_income_fund_detail`, `etf_options_listings`, `etf_signal_performance`, `etf_global_stats` |
| **TraderMatrix flow** (optional, see below) | `get_market_pulse`, `get_market_stats`, `get_put_call_ratios`, `get_sector_flow`, `get_unusual_activity`, `get_signals`, `get_gex_overview`, `get_earnings_calendar`, `get_earnings_flow`, `get_politician_trades` |

**Screening and breadth use a fixed universe.** `analyze_breadth`, `detect_market_top` and the
screeners' default candidate lists measure ~100 large caps across all 11 sectors
(`mcp_server/universe.py`), not the whole exchange, and their output says so. For full-market
screening and options flow, point your agent at the [TraderMatrix](https://tradermatrix.pro) MCP
alongside this one.

### Configuration

| Env var | Needed for | Notes |
|---|---|---|
| `SEC_USER_AGENT` | SEC EDGAR tools | SEC has no API key; the User-Agent IS the credential and must name a real contact: `"Your Project (contact: you@example.com)"`. Without it those tools return a clean error. |
| `TRADERMATRIX_API_URL`, `TRADERMATRIX_EMAIL`, `TRADERMATRIX_PASSWORD` | TraderMatrix flow tools | Off unless the URL is set. They log in as one account, so don't enable them on a server other people call. |
| `MCP_TRANSPORT` | Serving over HTTP | `stdio` (default), `sse`, or `streamable-http` |
| `MCP_HOST`, `MCP_PORT`, `MCP_SSE_PATH` | HTTP only | Defaults `127.0.0.1`, `8401`, `/mcp/sse` |
| `MCP_ALLOWED_HOSTS` | HTTP behind a proxy | Comma-separated public hostnames. Requests with any other `Host` get 421. |

The 17 `etf_*` tools need nothing: [api.tickertrace.pro](https://api.tickertrace.pro) is open.

## Quickstart

```bash
git clone https://github.com/mphinance/momentum-mcp.git
cd momentum-mcp
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m pytest tests/ -q -m "not live"   # offline suite
```

Or run it as an HTTP server in Docker:

```bash
docker build -t momentum-mcp .
docker run -p 8000:8000 -e SEC_USER_AGENT="Your Project (contact: you@example.com)" momentum-mcp
# → SSE endpoint at http://localhost:8000/mcp/sse
```

## Connect Your Client

### Claude Desktop

The most popular MCP client. Add to your `claude_desktop_config.json` (located at `~/Library/Application Support/Claude/` on macOS or `%APPDATA%\Claude\` on Windows):

```json
{
  "mcpServers": {
    "momentum": {
      "command": "python",
      "args": ["-m", "mcp_server.server"],
      "cwd": "/absolute/path/to/momentum-mcp",
      "env": {
        "VIRTUAL_ENV": "/absolute/path/to/momentum-mcp/.venv",
        "PATH": "/absolute/path/to/momentum-mcp/.venv/bin:$PATH"
      }
    }
  }
}
```

Restart Claude Desktop. You'll see the 🔨 tools icon — click it to verify all 60 tools are loaded.

---

### Cursor

Add to `.cursor/mcp.json` in your project root (or global config at `~/.cursor/mcp.json`):

```json
{
  "mcpServers": {
    "momentum": {
      "command": "/absolute/path/to/momentum-mcp/.venv/bin/python",
      "args": ["-m", "mcp_server.server"],
      "cwd": "/absolute/path/to/momentum-mcp"
    }
  }
}
```

The tools will be available in Cursor's Agent mode. Ask it to "analyze NVDA's technicals" or "chart NVDA over the last 6 months."

---

### VS Code + GitHub Copilot

MCP is generally available in GitHub Copilot (VS Code 1.86+). Add to your `.vscode/mcp.json`:

```json
{
  "servers": {
    "momentum": {
      "command": "/absolute/path/to/momentum-mcp/.venv/bin/python",
      "args": ["-m", "mcp_server.server"],
      "cwd": "/absolute/path/to/momentum-mcp"
    }
  }
}
```

Enable Agent mode in the Copilot Chat panel — momentum tools will appear in the tool picker.

---

### Windsurf

Add to your Windsurf MCP config at `~/.codeium/windsurf/mcp_config.json`:

```json
{
  "mcpServers": {
    "momentum": {
      "command": "/absolute/path/to/momentum-mcp/.venv/bin/python",
      "args": ["-m", "mcp_server.server"],
      "cwd": "/absolute/path/to/momentum-mcp"
    }
  }
}
```

Cascade will automatically discover the tools. Use them in any Windsurf chat.

---

### Cline (VS Code Extension)

Open Cline's MCP settings (gear icon → MCP Servers → "Edit MCP Settings") and add:

```json
{
  "mcpServers": {
    "momentum": {
      "command": "/absolute/path/to/momentum-mcp/.venv/bin/python",
      "args": ["-m", "mcp_server.server"],
      "cwd": "/absolute/path/to/momentum-mcp"
    }
  }
}
```

Cline will list the tools in its server panel. Enable them and they're ready to use.

---

### Claude Code (CLI)

Add the server directly from the terminal:

```bash
claude mcp add momentum \
  /absolute/path/to/momentum-mcp/.venv/bin/python \
  -m mcp_server.server \
  --cwd /absolute/path/to/momentum-mcp
```

Verify it's connected:

```bash
claude mcp list
```

---

### Any Other MCP Client

momentum-mcp uses the **stdio** transport (the MCP default). Any client that supports stdio can connect by running:

```bash
/path/to/.venv/bin/python -m mcp_server.server
```

That's it. No HTTP server, no ports, no auth — just stdin/stdout.

## Project Structure

```
momentum-mcp/
├── requirements.txt
├── Dockerfile               # SSE server on :8000
├── tests/                   # python -m pytest tests/ -q -m "not live"
└── mcp_server/
    ├── server.py            # FastMCP entry point — registers every tool
    ├── data.py              # yfinance OHLCV with async wrapper
    ├── indicators.py        # technical indicators in plain pandas
    ├── technicals.py        # indicator suite + interpretation
    ├── universe.py          # fixed large-cap universe: breadth, leaders, default candidates
    ├── charts.py            # mplfinance candlestick + volume charts
    ├── news.py              # feedparser RSS + trafilatura extraction
    ├── edgar.py             # SEC EDGAR client — no API key, User-Agent only
    ├── edgar_tools.py       # get_sec_filings/financials/shares_outstanding/stakes_held
    ├── tickertrace.py       # api.tickertrace.pro client — no key, no account
    ├── tickertrace_tools.py # 17 etf_* institutional ETF holdings tools
    ├── tradermatrix.py      # optional TraderMatrix REST client
    └── ...                  # options, backtest, screeners, macro/regime, knowledge base
```

## Tech Stack

| Library | Role |
|---|---|
| [FastMCP](https://gofastmcp.com/) | MCP server framework (3.x / 4.x) |
| [yfinance](https://pypi.org/project/yfinance/) | Yahoo Finance OHLCV, fundamentals, options chains, earnings dates |
| [pandas](https://pandas.pydata.org/) | Data and the in-house indicator library |
| [mplfinance](https://pypi.org/project/mplfinance/) | Financial chart rendering |
| [SciPy](https://scipy.org/) | Black-Scholes and distribution modeling |
| [feedparser](https://pypi.org/project/feedparser/) | RSS/Atom feed parsing |
| [trafilatura](https://pypi.org/project/trafilatura/) | Web article text extraction |
| [ChromaDB](https://www.trychroma.com/) | Knowledge-base vector store |
| [requests](https://pypi.org/project/requests/) / [httpx](https://pypi.org/project/httpx/) | SEC EDGAR and TickerTrace clients |

## Example Prompts

> "Get me a year of daily data for NVDA and analyze the technicals"

> "Generate a candlestick chart for AAPL over the past year"

> "How healthy is market breadth right now, and are we seeing distribution days?"

> "Find the best covered call to sell on AAPL with a $20k budget"

> "Backtest the EMA crossover on SPY and walk-forward test it"

> "What did Apple file with the SEC this month, and how have its margins trended?"

> "Which ETFs have been adding NVDA, and is that a divergence from the price action?"

## License

Apache-2.0 — see [`LICENSE`](LICENSE).
