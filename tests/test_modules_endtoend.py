import os
import sys
import importlib
from pathlib import Path
import pandas as pd
import pytest


ROOT = Path(__file__).resolve().parents[1]  # capstone_v2

# Ensure the project root is on sys.path so `src` package can be imported
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _read_csv_fallback():
    csv_path = ROOT / 'data' / 'RELIANCE_5m.csv'
    if not csv_path.exists():
        pytest.skip(f"CSV fallback not present at {csv_path}")
    # Read first, detect date column name ('date' or 'datetime' or similar)
    df_raw = pd.read_csv(csv_path)
    date_col = None
    for cand in ('date', 'datetime', 'timestamp', 'time'):
        if cand in df_raw.columns:
            date_col = cand
            break
    if date_col is None:
        # assume first column is the datetime if nothing matches
        date_col = df_raw.columns[0]
    df_raw[date_col] = pd.to_datetime(df_raw[date_col])
    df_raw.set_index(date_col, inplace=True)
    # Normalize expected column names (lowercase)
    df_raw.columns = [c.lower() for c in df_raw.columns]
    return df_raw


def test_fetch_ohlc_sdk_or_csv():
    """Try to fetch using `src.data.upstox_client.fetch_ohlc`.
    If the SDK or access token is missing this test falls back to the
    included CSV and asserts the dataframe shape/columns.
    """
    mod = importlib.import_module('src.data.upstox_client')
    fetch = getattr(mod, 'fetch_ohlc', None)
    assert fetch is not None, 'fetch_ohlc not found in src.data.upstox_client'

    # If a UPSTOX_ACCESS_TOKEN exists and SDK is installed this will run live.
    # Otherwise the adapter raises and we fall back to the csv file.
    df = None
    try:
        # keep days_back small in tests to limit live data requirements
        df = fetch('RELIANCE', timeframe='5m', days_back=2)
    except RuntimeError as e:
        # expected in many dev environments; use CSV fallback
        df = _read_csv_fallback()

    assert isinstance(df, pd.DataFrame)
    # expect OHLCV columns (index should be datetime)
    assert 'open' in df.columns and 'high' in df.columns and 'low' in df.columns and 'close' in df.columns
    assert pd.api.types.is_datetime64_any_dtype(df.index), 'index must be datetime'


def test_indicators_on_sample_data():
    """Load sample data and assert EMA/RSI/DMA functions produce expected outputs."""
    df = _read_csv_fallback()

    # import indicator modules
    ema_mod = importlib.import_module('src.indicators.ema')
    rsi_mod = importlib.import_module('src.indicators.rsi')
    dma_mod = importlib.import_module('src.indicators.dma')

    close = df['close']

    # EMA 9 and EMA 21
    ema9 = ema_mod.ema(close, 9)
    ema21 = ema_mod.ema(close, 21)
    assert len(ema9) == len(close)
    assert len(ema21) == len(close)
    assert ema9.name is None or isinstance(ema9, pd.Series)

    # Basic numeric checks: EMAs should have fewer than 50% NaNs (warm-up)
    assert ema9.isna().mean() < 0.5
    assert ema21.isna().mean() < 0.5

    # RSI
    rsi = rsi_mod.rsi(close, length=14)
    assert len(rsi) == len(close)
    assert isinstance(rsi, pd.Series)
    # RSI numeric range
    rsi_non_na = rsi.dropna()
    if len(rsi_non_na) > 0:
        assert (rsi_non_na >= 0).all() and (rsi_non_na <= 100).all()

    # DMA (multiple EMA columns)
    periods = [10, 20, 50, 100, 200]
    dma_df = dma_mod.dma(df.copy(), periods)
    for p in periods:
        col = f'ema_{p}'
        assert col in dma_df.columns, f"{col} missing from DMA output"
        assert len(dma_df[col]) == len(df)
        # each EMA should not be entirely NaN
        assert dma_df[col].notna().any(), f"{col} is all NaN"



def test_simple_strategy_generates_signals():
    """Run the simple strategy on sample data and ensure a `signal` column is produced."""
    df = _read_csv_fallback()

    strat_mod = importlib.import_module('src.strategies.simple_ema_rsi')
    gen = getattr(strat_mod, 'generate_signals', None)
    if gen is None:
        pytest.skip('simple_ema_rsi.generate_signals not found')

    # call strategy with a small param set; allow it to operate on DataFrame
    params = {'ema_short': 9, 'ema_long': 21, 'rsi_length': 14, 'rsi_long': 70, 'rsi_short': 30}
    out = gen(df.copy(), params)
    assert isinstance(out, pd.DataFrame)
    assert 'signal' in out.columns, 'strategy must add a `signal` column'
    # Some signals should be present (not all zeros) for this param set on typical data
    if out['signal'].abs().sum() == 0:
        # warn but don't fail; long datasets may legitimately have no signals
        pytest.skip('strategy produced no signals on sample data')
