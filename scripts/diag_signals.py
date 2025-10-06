import pandas as pd

p = 'data/backtests/signals_RELIANCE.csv'
print('Reading', p)
df = pd.read_csv(p, parse_dates=['datetime'], index_col='datetime')
# convert numeric columns
for c in ['ema_9', 'ema_21', 'rsi']:
    df[c] = pd.to_numeric(df[c], errors='coerce')

prev_fast = df['ema_9'].shift(1)
prev_slow = df['ema_21'].shift(1)
fast = df['ema_9']
slow = df['ema_21']

cross_up = (prev_fast <= prev_slow) & (fast > slow)
cross_down = (prev_fast >= prev_slow) & (fast < slow)

rsi_lower = df['rsi'] < 30
rsi_upper = df['rsi'] > 70

print('\nRows total:', len(df))
print('cross_up count:', int(cross_up.sum()))
print('cross_down count:', int(cross_down.sum()))
print('rsi<30 count:', int(rsi_lower.sum()))
print('rsi>70 count:', int(rsi_upper.sum()))
print('\ncross_up & rsi<30 count:', int((cross_up & rsi_lower).sum()))
print('cross_down & rsi>70 count:', int((cross_down & rsi_upper).sum()))

print('\nFirst 5 EMA cross up examples:')
print(df.loc[cross_up].head(5)[['open','close','ema_9','ema_21','rsi','signal']])

print('\nFirst 5 rows where RSI < 30:')
print(df.loc[rsi_lower].head(5)[['open','close','ema_9','ema_21','rsi','signal']])

print('\nAny rows where both conditions hold (would generate signal=1 or -1):')
print(df.loc[cross_up & rsi_lower].head(10)[['open','close','ema_9','ema_21','rsi','signal']])
print(df.loc[cross_down & rsi_upper].head(10)[['open','close','ema_9','ema_21','rsi','signal']])

print('\nSample tail (last 10 rows):')
print(df.tail(10)[['open','close','ema_9','ema_21','rsi','signal']])
