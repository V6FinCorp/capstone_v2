import os
import json
import pandas as pd
from ..config.loader import load_config
from ..data.upstox_loader import fetch_ohlc
from ..strategies.simple_ema_rsi import generate_signals
from ..backtest.runner import run_backtest
from ..reports.reports import save_performance_pdf


def main(config_path: str = None):
    cfg = load_config(config_path)
    symbols = cfg.get("symbols", [])
    out_dir = cfg.get("output", {}).get("backtest_dir", "data/backtests")
    os.makedirs(out_dir, exist_ok=True)

    # project root (capstone_v2)
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))

    all_stats = {}
    for sym in symbols:
        print(f"Fetching {sym}...")
        df = None
        # Try vendor scanners' data_loader first (will fetch intraday current day and merge with historical)
        try:
            vendor_dl = None
            vendor_path = os.path.abspath(os.path.join(project_root, '..', 'upstox-automated-trader', 'src', 'vendor', 'scanners', 'data_loader'))
            if os.path.exists(vendor_path):
                import sys as _sys
                _sys.path.insert(0, vendor_path)
                try:
                    from data_loader import fetch_data_for_symbol as _fetch_data_for_symbol
                    csv_path = _fetch_data_for_symbol(sym, cfg.get('days_back', 180))
                    if csv_path and os.path.exists(csv_path):
                        print(f"Loading vendor combined CSV for {sym} from {csv_path}")
                        try:
                            df = pd.read_csv(csv_path, parse_dates=[0], index_col=0)
                        except Exception:
                            df = pd.read_csv(csv_path)
                except Exception:
                    # vendor loader not usable; continue
                    pass
        except Exception:
            pass
        # Try Upstox fetch next (only if vendor loader didn't provide data)
        if df is None:
            try:
                df = fetch_ohlc(sym, timeframe=cfg.get("timeframes", ["5m"])[0], days_back=cfg.get("days_back", 180))
            except Exception as e:
                print(f"Upstox fetch failed for {sym}: {e}")
        # Fallback: CSV data_source in config
        if df is None:
            csv_source = cfg.get("data_source_csv")
            if csv_source:
                csv_path = csv_source.get(sym)
                if csv_path:
                    # Resolve relative paths relative to project root (capstone_v2)
                    project_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
                    resolved = csv_path if os.path.isabs(csv_path) else os.path.join(project_root, csv_path)
                    if os.path.exists(resolved):
                        print(f"Loading CSV fallback for {sym} from {resolved}")
                        df = pd.read_csv(resolved, parse_dates=[0], index_col=0)
                    else:
                        print(f"CSV fallback path does not exist: {resolved}")
            if df is None:
                print(f"No data for {sym}, skipping")
                continue
        print("Computing signals...")
        signals = generate_signals(df, cfg.get("strategy", {}).get("params", {}))
        # ensure signals index/name
        try:
            signals.index.name = "datetime"
        except Exception:
            pass
        signals_path = os.path.join(out_dir, f"signals_{sym}.csv")
        try:
            # Ensure all float columns are written with exactly two decimal places
            try:
                save_df = signals.copy()
                import pandas as _pd
                for col in save_df.columns:
                    try:
                        if _pd.api.types.is_float_dtype(save_df[col].dtype):
                            save_df[col] = save_df[col].apply(lambda v: f"{v:.2f}" if _pd.notnull(v) else "")
                    except Exception:
                        # ignore formatting errors per-column
                        continue
            except Exception:
                save_df = signals
            save_df.to_csv(signals_path)
            print(f"Saved signals to {signals_path}")
        except Exception as e:
            print(f"Failed to save signals CSV: {e}")
        print("Running backtest...")
        bt = run_backtest(df.rename(columns={"close": "Close", "open": "Open", "high": "High", "low": "Low"}), signals, cfg.get("backtest", {}))
        stats = bt.get("stats")
        trades_df = bt.get("trades")
        equity_series = bt.get("equity")
        all_stats[sym] = str(stats)
        print(f"Backtest stats for {sym}:\n{all_stats[sym]}")
        # save trades and stats
        trades_path = os.path.join(out_dir, f"trades_{sym}.csv")
        try:
            if trades_df is not None and not trades_df.empty:
                trades_df.to_csv(trades_path, index=False)
                print(f"Saved trades to {trades_path}")
            else:
                print("No trades to save")
        except Exception as e:
            print(f"Failed to save trades CSV: {e}")

        stats_path = os.path.join(out_dir, f"stats_{sym}.txt")
        try:
            with open(stats_path, "w", encoding="utf-8") as sf:
                sf.write(str(stats))
            print(f"Saved stats to {stats_path}")
        except Exception as e:
            print(f"Failed to save stats: {e}")
        pdf_path = os.path.join(out_dir, f"{sym}_performance.pdf")
        try:
            save_performance_pdf(equity_series, trades_df, pdf_path)
            print(f"Saved performance to {pdf_path}")
        except Exception as e:
            print(f"Failed to save PDF: {e}")

    print("Done")


if __name__ == '__main__':
    main()
