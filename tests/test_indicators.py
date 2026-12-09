"""mcp_server/indicators.py must reproduce pandas-ta 0.4.71b0, which it replaced.

Reference values were captured from pandas-ta 0.4.71b0 on pandas 2.3.3 with the
seeded series below. CCI is the exception: pandas-ta returned -2953 for this
input, outside any sane CCI range, so it is checked against the textbook formula.
"""

import numpy as np
import pandas as pd
import pytest

from mcp_server import indicators as ta


@pytest.fixture(scope="module")
def bars():
    rng = np.random.default_rng(7)
    n = 300
    c = pd.Series(100 + np.cumsum(rng.normal(0, 1, n)))
    h = c + rng.uniform(0.1, 2, n)
    l = c - rng.uniform(0.1, 2, n)
    return h, l, c


def last(x):
    return float(x.iloc[-1])


def test_single_series_match_pandas_ta(bars):
    h, l, c = bars
    assert last(ta.rsi(c, 14)) == pytest.approx(58.376369, abs=1e-5)
    assert last(ta.ema(c, 20)) == pytest.approx(59.219303, abs=1e-5)
    assert last(ta.sma(c, 50)) == pytest.approx(58.151007, abs=1e-5)
    assert last(ta.atr(h, l, c, 14)) == pytest.approx(2.212748, abs=1e-5)
    assert last(ta.willr(h, l, c, 14)) == pytest.approx(-32.971795, abs=1e-5)


def test_macd_columns_are_named_and_not_swapped(bars):
    _, _, c = bars
    m = ta.macd(c).iloc[-1]
    # pandas-ta's column order is MACD, HISTOGRAM, SIGNAL; the old callers read
    # column 1 as the signal line. Named columns make that mistake impossible.
    assert m["macd"] == pytest.approx(0.592248, abs=1e-5)
    assert m["signal"] == pytest.approx(0.268363, abs=1e-5)
    assert m["histogram"] == pytest.approx(0.323885, abs=1e-5)
    assert m["histogram"] == pytest.approx(m["macd"] - m["signal"], abs=1e-9)


def test_adx_columns_are_named(bars):
    h, l, c = bars
    a = ta.adx(h, l, c).iloc[-1]
    # pandas-ta 0.4 put ADXR in column 1, so positional reads got ADXR as +DI.
    assert a["adx"] == pytest.approx(15.308978, abs=1e-5)
    assert a["plus_di"] == pytest.approx(19.743172, abs=1e-5)
    assert a["minus_di"] == pytest.approx(15.222543, abs=1e-5)


def test_stoch_and_bbands(bars):
    h, l, c = bars
    s = ta.stoch(h, l, c).iloc[-1]
    assert s["k"] == pytest.approx(67.731195, abs=1e-5)
    assert s["d"] == pytest.approx(70.831882, abs=1e-5)
    b = ta.bbands(c).iloc[-1]
    assert b["lower"] == pytest.approx(55.31133, abs=1e-5)
    assert b["mid"] == pytest.approx(58.584423, abs=1e-5)
    assert b["upper"] == pytest.approx(61.857516, abs=1e-5)


def test_cci_textbook(bars):
    h, l, c = bars
    tp = (h + l + c) / 3
    w = tp.iloc[-20:].to_numpy()
    expected = (w[-1] - w.mean()) / (0.015 * np.mean(np.abs(w - w.mean())))
    assert last(ta.cci(h, l, c, 20)) == pytest.approx(expected, rel=1e-9)
    assert -500 < last(ta.cci(h, l, c, 20)) < 500


def test_short_input_is_nan_not_error():
    s = pd.Series([1.0, 2.0, 3.0])
    assert ta.ema(s, 20).isna().all()
    assert ta.rsi(s, 14).isna().all()
