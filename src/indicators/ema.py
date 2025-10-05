import pandas as pd


def ema(series: pd.Series, span: int) -> pd.Series:
    """Compute Exponential Moving Average"""
    return series.ewm(span=span, adjust=False).mean()
