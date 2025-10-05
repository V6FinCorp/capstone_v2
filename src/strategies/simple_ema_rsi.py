import pandas as pd
from typing import Dict

from ..indicators.ema import ema
from ..indicators.rsi import rsi


def generate_signals(df: pd.DataFrame, params: Dict) -> pd.DataFrame:
    """Simple strategy: long when fast EMA crosses above slow EMA and RSI < threshold

    Produces a DataFrame with a 'signal' column: 1 for long entry, -1 for short entry, 0 for none.
    """
    fast = params.get("fast", 9)
    slow = params.get("slow", 21)
    rsi_len = params.get("rsi_len", 14)
    rsi_thresh = params.get("rsi_threshold", 30)

    out = df.copy()
    out[f"ema_{fast}"] = ema(out["close"], fast)
    out[f"ema_{slow}"] = ema(out["close"], slow)
    out["rsi"] = rsi(out["close"], rsi_len)

    out["signal"] = 0
    # EMA cross: use previous values to detect cross
    prev_fast = out[f"ema_{fast}"].shift(1)
    prev_slow = out[f"ema_{slow}"].shift(1)

    cross_up = (prev_fast <= prev_slow) & (out[f"ema_{fast}"] > out[f"ema_{slow}"])
    cross_down = (prev_fast >= prev_slow) & (out[f"ema_{fast}"] < out[f"ema_{slow}"])

    out.loc[cross_up & (out["rsi"] < rsi_thresh), "signal"] = 1
    out.loc[cross_down & (out["rsi"] > (100 - rsi_thresh)), "signal"] = -1

    return out