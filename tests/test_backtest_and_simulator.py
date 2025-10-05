import sys
from pathlib import Path
import importlib
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _read_csv_fallback():
    csv_path = ROOT / 'data' / 'RELIANCE_5m.csv'
    if not csv_path.exists():
        pytest.skip(f"CSV fallback not present at {csv_path}")
    df_raw = pd.read_csv(csv_path)
    date_col = None
    for cand in ('date', 'datetime', 'timestamp', 'time'):
        if cand in df_raw.columns:
            date_col = cand
            break
    if date_col is None:
        date_col = df_raw.columns[0]
    df_raw[date_col] = pd.to_datetime(df_raw[date_col])
    df_raw.set_index(date_col, inplace=True)
    df_raw.columns = [c.lower() for c in df_raw.columns]
    return df_raw


def _make_signals(index, long_idx=None, exit_idx=None):
    sig = pd.Series(0, index=index)
    if long_idx is not None and long_idx < len(index):
        sig.iloc[long_idx] = 1
    if exit_idx is not None and exit_idx < len(index):
        sig.iloc[exit_idx] = -1
    return pd.DataFrame({'signal': sig})


def test_simulator_runs_and_returns_trades_equity():
    sim_mod = importlib.import_module('src.backtest.simulator')
    df = _read_csv_fallback()

    # create signals that enter early and exit later
    n = len(df)
    if n < 5:
        pytest.skip('sample CSV too small for simulator test')
    # pick indices: enter at 1, exit at min(4, n-1)
    enter = 1
    exit_i = min(4, n-1)
    signals = _make_signals(df.index, long_idx=enter, exit_idx=exit_i)

    cfg = {'risk': {'stop_loss_pct': 0.01, 'risk_reward': 2.0}, 'backtest': {'initial_cash': 100000}}
    res = sim_mod.simulate_from_signals(df.copy(), signals, cfg)

    assert isinstance(res, dict)
    trades = res.get('trades')
    equity = res.get('equity')
    assert isinstance(trades, pd.DataFrame)
    assert isinstance(equity, pd.Series)
    # Equity should at least have length > 0 and start with initial cash
    assert len(equity) > 0
    assert equity.iloc[0] == pytest.approx(100000, rel=1e-6)


def test_run_backtest_uses_simulator_fallback_and_returns_structures():
    runner = importlib.import_module('src.backtest.runner')
    df = _read_csv_fallback()

    n = len(df)
    if n < 6:
        pytest.skip('sample CSV too small for backtest runner test')

    signals = _make_signals(df.index, long_idx=1, exit_idx=min(5, n-1))

    cfg = {'backtest': {'initial_cash': 100000}, 'risk': {'stop_loss_pct': 0.01, 'risk_reward': 2.0}, 'initial_cash': 100000}

    out = runner.run_backtest(df.copy(), signals, cfg)
    assert isinstance(out, dict)
    assert 'trades' in out and 'equity' in out and 'stats' in out

    trades = out['trades']
    equity = out['equity']
    # trades should be a DataFrame, equity a Series
    assert isinstance(trades, pd.DataFrame)
    assert isinstance(equity, (pd.Series, pd.DataFrame))
    # equity should not be empty (simulator sets equity)
    assert len(equity) > 0
