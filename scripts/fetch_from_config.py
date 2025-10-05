"""Fetch data per capstone_v2/config/config.json and write CSVs into capstone_v2/data.

Behavior:
- Reads `config.json` for symbols, timeframes and days_back.
- For each symbol/timeframe tries `capstone_v2.src.data.upstox_client.fetch_ohlc`.
- On success writes CSV to `capstone_v2/data/{SYMBOL}_{TF}.csv`.
- On failure falls back to `config['data_source_csv'][SYMBOL]` (if present) and copies that file.

This keeps behavior aligned with the vendor data loader: prefer live fetch, but allow a
local CSV fallback for offline/dev runs.
"""
import sys
from pathlib import Path
import json
import shutil
import traceback


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from capstone_v2.src.data import upstox_client as adapter


def load_config():
    cfg_path = ROOT / 'capstone_v2' / 'config' / 'config.json'
    with cfg_path.open('r', encoding='utf-8') as fh:
        return json.load(fh)


def ensure_data_dir():
    d = ROOT / 'capstone_v2' / 'data'
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_df(df, path: Path):
    # write CSV with timezone-aware ISO index as 'date' column
    df = df.copy()
    if df.index.name is None:
        df.index.name = 'date'
    df.reset_index(inplace=True)
    df.to_csv(path, index=False)


def main():
    cfg = load_config()
    data_dir = ensure_data_dir()

    symbols = cfg.get('symbols', [])
    days_back = cfg.get('days_back', 30)
    timeframes = cfg.get('timeframes', ['5m'])
    # optional data_fetch settings
    data_fetch_cfg = cfg.get('data_fetch', {}) or {}
    chunk_days = data_fetch_cfg.get('chunk_days', 30)
    log_chunks = data_fetch_cfg.get('log_chunks', False)
    simple_fetch = data_fetch_cfg.get('simple_fetch', True)
    csv_map = cfg.get('data_source_csv', {}) or {}

    for sym in symbols:
        for tf in timeframes:
            out_name = f"{sym}_{tf}.csv"
            out_path = data_dir / out_name
            print(f"Fetching {sym} {tf} (days_back={days_back}) -> {out_path}")

            def _attempt_fetch(tf_local, db_local):
                try:
                    df_local = adapter.fetch_ohlc(sym, timeframe=tf_local, days_back=db_local, chunk_days=chunk_days, chunk_verbose=log_chunks, simple_fetch=simple_fetch)
                    if df_local is None or getattr(df_local, 'shape', (0,))[0] == 0:
                        raise RuntimeError('Empty dataframe returned')
                    return df_local
                except Exception as e_local:
                    msg = str(e_local)
                    print(f"Live fetch failed for {sym} {tf_local} (days_back={db_local}): {msg}")
                    return e_local

            result = _attempt_fetch(tf, days_back)

            # If error and the error mentions invalid date range, try a smaller window
            if isinstance(result, Exception):
                err_msg = str(result)
                if ('Invalid date range' in err_msg) or ('UDAPI1148' in err_msg) or ('Invalid date range' in err_msg.lower()):
                    # for minute-based timeframes, try with a smaller days_back (10)
                    if tf.endswith('m') and days_back > 10:
                        print(f"Retrying {sym} {tf} with smaller days_back=10 due to invalid date range")
                        result = _attempt_fetch(tf, 10)
                # if still error and minute timeframe not 30m, try 30m historical as a fallback
            if isinstance(result, Exception):
                if tf.endswith('m') and tf != '30m':
                    print(f"Attempting fallback to 30m for {sym}")
                    result = _attempt_fetch('30m', min(days_back, 30))

            if isinstance(result, Exception):
                # final failure: fallback to configured CSV if present
                mapped = csv_map.get(sym)
                if mapped:
                    src = ROOT / 'capstone_v2' / mapped
                    if src.exists():
                        try:
                            # avoid copying file onto itself
                            if src.resolve() == out_path.resolve():
                                print(f"Fallback CSV {src} is same as destination; leaving as-is")
                            else:
                                shutil.copy(src, out_path)
                                print(f"Copied fallback CSV {src} -> {out_path}")
                        except Exception as copy_e:
                            print(f"Failed to copy fallback CSV: {copy_e}")
                    else:
                        print(f"Configured fallback CSV for {sym} not found: {src}")
                else:
                    print(f"No CSV fallback for {sym}; skipping.")
            else:
                # success, save dataframe
                df = result
                try:
                    save_df(df, out_path)
                    print(f"Wrote {out_path} ({df.shape[0]} rows)")
                except Exception as write_e:
                    print(f"Failed to write CSV {out_path}: {write_e}")


if __name__ == '__main__':
    main()
