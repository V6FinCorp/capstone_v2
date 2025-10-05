import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from backtesting import Backtest, Strategy

# create sample data
idx = pd.date_range(start='2024-01-01 09:15', periods=20, freq='5T')
close = np.linspace(100, 120, len(idx)) + np.random.normal(0, 0.5, len(idx))
openp = close - np.random.normal(0, 0.2, len(idx))
high = np.maximum(openp, close) + 0.2
low = np.minimum(openp, close) - 0.2

df = pd.DataFrame({'Open': openp, 'High': high, 'Low': low, 'Close': close}, index=idx)

# simple signals: buy at first row
signals = pd.DataFrame(index=df.index)
signals['signal'] = 0
signals.iloc[1, signals.columns.get_loc('signal')] = 1
signals.iloc[10, signals.columns.get_loc('signal')] = -1

class SignalsStrategy(Strategy):
    def init(self):
        pass
    def next(self):
        i = len(self.data) - 1
        sig = signals.iloc[i]['signal'] if i < len(signals) else 0
        if sig == 1 and not self.position:
            self.buy()
        elif sig == -1 and not self.position:
            self.sell()

bt = Backtest(df, SignalsStrategy, cash=100000, commission=0.0)
stats = bt.run()
print('stats type:', type(stats))
print(stats)

print('\nAttributes on Backtest object:')
for a in ['trades', '_trades', 'trades_df', '_trades_df', '_equity_curve', '_equity', 'equity', 'equity_curve']:
    print(a, 'exists:', hasattr(bt, a))

# try to access common internals
for attr in dir(bt):
    if attr.startswith('_') and 'equity' in attr:
        try:
            val = getattr(bt, attr)
            print(attr, '->', type(val))
        except Exception as e:
            print(attr, '-> error', e)

# Inspect bt._trades if present
if hasattr(bt, '_trades'):
    print('\n_bt._trades type:', type(bt._trades))
    try:
        print(bt._trades.head())
    except Exception as e:
        print('Error printing _trades:', e)

# Try to call bt._equity_curve
for candidate in ('_equity_curve', '_equity', 'equity'):
    if hasattr(bt, candidate):
        try:
            val = getattr(bt, candidate)
            print(candidate, 'type:', type(val))
        except Exception as e:
            print(candidate, 'error:', e)

print('\nDone')
