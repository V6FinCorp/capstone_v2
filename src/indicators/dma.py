import pandas as pd
from typing import List


def dma(df: pd.DataFrame, periods: List[int]) -> pd.DataFrame:
    """Directional moving averages: compute EMAs for periods and return columns"""
    out = df.copy()
    for p in periods:
        out[f"ema_{p}"] = out["close"].ewm(span=p, adjust=False).mean()
    return out
