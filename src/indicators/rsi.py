import pandas as pd


def rsi(series: pd.Series, length: int = 14) -> pd.Series:
    """Calculate RSI using RMA (TradingView-like) smoothing."""
    delta = series.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)

    # Use RMA-style smoothing via ewm with alpha=1/length
    min_periods = max(1, length // 2)
    avg_gain = gain.ewm(alpha=1.0 / length, adjust=False, min_periods=min_periods).mean()
    avg_loss = loss.ewm(alpha=1.0 / length, adjust=False, min_periods=min_periods).mean()

    rs = avg_gain / avg_loss
    # protect against division issues
    rs = rs.replace([float('inf'), -float('inf')], 0.0)

    rsi_series = 100.0 - (100.0 / (1.0 + rs))

    # handle edge cases
    rsi_series = rsi_series.where(avg_loss != 0, 100.0)
    rsi_series = rsi_series.where(avg_gain != 0, 0.0)

    return rsi_series
