import pandas as pd
import numpy as np
from capstone_v2.src.indicators.ema import ema
from capstone_v2.src.indicators.rsi import rsi


def test_ema():
    s = pd.Series([1, 2, 3, 4, 5], dtype=float)
    e = ema(s, span=3)
    assert not e.isna().all()
    assert e.iloc[-1] > e.iloc[0]


def test_rsi():
    s = pd.Series([1, 2, 3, 2, 1, 0, 1, 2, 3, 4], dtype=float)
    r = rsi(s, length=3)
    assert r.iloc[-1] <= 100
    assert r.iloc[-1] >= 0
