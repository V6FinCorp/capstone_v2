from capstone_v2.src.data.upstox_client import fetch_ohlc
import os
from pathlib import Path
try:
    from dotenv import load_dotenv
except Exception:
    load_dotenv = None

if __name__ == '__main__':
    # Attempt to load a .env from the upstox-automated-trader repo if present
    repo_dotenv = Path(__file__).resolve().parents[2] / 'upstox-automated-trader' / '.env'
    if load_dotenv and repo_dotenv.exists():
        load_dotenv(dotenv_path=str(repo_dotenv))
        print(f'Loaded .env from {repo_dotenv}')

    symbol = 'RELIANCE'
    try:
        df = fetch_ohlc(symbol, timeframe='5m', days_back=5)
        print(df.head())
    except Exception as e:
        print('Fetch error:', e)
