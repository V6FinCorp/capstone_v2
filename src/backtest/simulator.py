import pandas as pd
from typing import Dict, Any
from ..risk.risk_manager import RiskManager


def simulate_from_signals(price_df: pd.DataFrame, signals_df: pd.DataFrame, cfg: Dict) -> Dict[str, Any]:
    """Simple deterministic simulator that executes signals sequentially.

    Assumptions:
    - signals_df has 'signal' column with 1/-1/0
    - price_df has 'open' and 'close' columns
    - strategy: enter at next bar open, exit on opposite signal or when stop/target reached
    - risk manager determines position size using stop loss distance

    Returns a dict with 'trades' DataFrame and 'equity' Series
    """
    rm = RiskManager(cfg.get('risk', {}))
    cash = cfg.get('backtest', {}).get('initial_cash', 100000)
    equity = []
    trades = []
    position = None
    entry_price = None
    stop = None
    target = None
    qty = 0

    # iterate rows
    for i in range(len(signals_df)):
        sig = signals_df['signal'].iloc[i]
        # use next bar open as execution price if available
        if i + 1 < len(price_df):
            exec_price = price_df['open'].iloc[i + 1]
        else:
            exec_price = price_df['close'].iloc[i]

        # if no position and signal to enter
        if position is None and sig != 0:
            # set stop and target as simple percentage from price (could be configured)
            rr = cfg.get('risk', {}).get('risk_reward', 2.0)
            stop_loss_pct = cfg.get('risk', {}).get('stop_loss_pct', 0.01)
            if sig == 1:
                stop = exec_price * (1 - stop_loss_pct)
                target = exec_price + (exec_price - stop) * rr
            else:
                stop = exec_price * (1 + stop_loss_pct)
                target = exec_price - (stop - exec_price) * rr

            qty = rm.position_size(exec_price, stop)
            if qty <= 0:
                # cannot size position
                equity.append(cash)
                continue
            position = sig
            entry_price = exec_price
            trades.append({'entry_time': signals_df.index[i], 'side': 'long' if sig==1 else 'short', 'entry_price': entry_price, 'qty': qty})

        # if in position, check stop/target at close
        if position is not None:
            last_price = price_df['close'].iloc[i]
            pnl = 0
            exit_trade = False
            if position == 1:
                if last_price <= stop:
                    pnl = (stop - entry_price) * qty
                    exit_trade = True
                elif last_price >= target:
                    pnl = (target - entry_price) * qty
                    exit_trade = True
            else:
                if last_price >= stop:
                    pnl = (entry_price - stop) * qty
                    exit_trade = True
                elif last_price <= target:
                    pnl = (entry_price - target) * qty
                    exit_trade = True

            # exit on opposite signal
            if not exit_trade and sig == -position:
                pnl = (last_price - entry_price) * qty * position * 1
                exit_trade = True

            if exit_trade:
                cash += pnl
                trades[-1].update({'exit_time': signals_df.index[i], 'exit_price': last_price, 'pnl': pnl})
                rm.apply_trade_result(pnl)
                position = None
                entry_price = None
                stop = None
                target = None
                qty = 0

        equity.append(cash)
        if rm.drawdown_exceeded():
            # stop simulation
            break

    trades_df = pd.DataFrame(trades)
    equity_series = pd.Series(equity, index=signals_df.index[:len(equity)])
    return {'trades': trades_df, 'equity': equity_series}
