import pandas as pd
from backtesting import Backtest, Strategy
from backtesting.lib import crossover
from typing import Dict


class _StrategyAdapter(Strategy):
    def init(self):
        self.data.Close = self.data.Close

    def next(self):
        pass


def run_backtest(df: pd.DataFrame, signals_df: pd.DataFrame, cfg: Dict) -> Dict:
    """Run a simple backtest using backtesting.py

    This adapter uses signals_df which contains a 'signal' column where 1=long, -1=short.
    For simplicity, we'll place market orders at next bar open when signal appears.
    """
    class SignalsStrategy(Strategy):
        def init(self):
            pass

        def next(self):
            i = len(self.data) - 1
            # backtesting lib uses index of rows; map to signals_df by position
            sig = signals_df.iloc[i]["signal"] if i < len(signals_df) else 0
            if sig == 1 and not self.position:
                self.buy()
            elif sig == -1 and not self.position:
                self.sell()

    bt = Backtest(df, SignalsStrategy, cash=cfg.get("initial_cash", 100000), commission=0.0)
    stats = bt.run()

    # Try to extract trades and equity series from stats (best-effort)
    trades_df = None
    equity_series = None
    import pandas as _pd

    # Inspect stats attributes for anything related to trades/equity
    for attr in dir(stats):
        low = attr.lower()
        if "trade" in low or "equity" in low:
            try:
                val = getattr(stats, attr)
            except Exception:
                continue
            if val is None:
                continue
            # Normalize trades-like objects to DataFrame
            if "trade" in low:
                try:
                    trades_df = _pd.DataFrame(val)
                except Exception:
                    try:
                        # maybe it's already a DataFrame-like
                        trades_df = val
                    except Exception:
                        trades_df = None
            # Normalize equity-like to Series
            if "equity" in low and equity_series is None:
                try:
                    equity_series = _pd.Series(val)
                except Exception:
                    try:
                        equity_series = val
                    except Exception:
                        equity_series = None

    # Fallbacks: empty structures if nothing found
    if trades_df is None:
        trades_df = _pd.DataFrame()
    if equity_series is None:
        equity_series = _pd.Series(dtype=float)

    # If no trades were captured, fall back to deterministic simulator
    if trades_df.empty or equity_series.empty:
        try:
            from .simulator import simulate_from_signals
            # signals_df expected to align with df index; try to provide matching inputs
            sim = simulate_from_signals(df.rename(columns=lambda c: c.lower()), signals_df, cfg)
            trades_df = sim.get('trades', trades_df)
            equity_series = sim.get('equity', equity_series)
        except Exception:
            # keep best-effort results
            pass

    return {"stats": stats, "trades": trades_df, "equity": equity_series}
