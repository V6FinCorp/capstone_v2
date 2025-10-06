import pandas as pd
p='data/backtests/signals_RELIANCE.csv'
df=pd.read_csv(p, parse_dates=['datetime'], index_col='datetime')
for c in ['ema_9','ema_21','rsi']:
    df[c]=pd.to_numeric(df[c], errors='coerce')
prev_fast=df['ema_9'].shift(1)
prev_slow=df['ema_21'].shift(1)
fast=df['ema_9']; slow=df['ema_21']
cross_up=(prev_fast <= prev_slow) & (fast > slow)
cross_down=(prev_fast >= prev_slow) & (fast < slow)
thr=50
rsi_lower = df['rsi'] < thr
rsi_upper = df['rsi'] > (100-thr)
print('rows', len(df))
print('cross_up', cross_up.sum(), 'cross_down', cross_down.sum())
print('rsi<',thr, rsi_lower.sum(), 'rsi>',100-thr, rsi_upper.sum())
print('cross_up & rsi<',thr, (cross_up & rsi_lower).sum())
print('cross_down & rsi>',100-thr, (cross_down & rsi_upper).sum())
print(df.loc[cross_up & rsi_lower].head(10)[['open','close','ema_9','ema_21','rsi','signal']])
print(df.loc[cross_down & rsi_upper].head(10)[['open','close','ema_9','ema_21','rsi','signal']])
