"""Upstox adapter: try to use SDK if available, else raise for live fetch.

This adapter is intentionally minimal. It will attempt to import a commonly
named SDK package (`upstox_client`) and provide a `fetch_ohlc` that mirrors
the signature used elsewhere. If the SDK isn't available, it will raise a
RuntimeError to avoid accidental network calls.
"""
from typing import Optional
import os
import json
from pathlib import Path
import pandas as pd

SDK_CANDIDATES = ["upstox_client", "upstox", "upstox_api", "upstox_sdk"]


def _import_sdk():
    """Try multiple candidate top-level module names for the Upstox SDK.

    Returns the imported module or None if none found.
    """
    for name in SDK_CANDIDATES:
        try:
            module = __import__(name)
            # record the resolved name in the module for downstream diagnostics
            setattr(module, '__upstox_module_name__', name)
            return module
        except Exception:
            continue
    return None


def _map_interval(tf: str) -> str:
    """Map common timeframe strings to Upstox SDK interval names"""
    # kept for compatibility but prefer using _resolve_intervals below
    tf = tf.lower().strip()
    if tf.endswith('m'):
        n = tf[:-1]
        if n == '1':
            return '1minute'
        return f"{n}minute"
    if tf in ('1d', 'd', 'day'):
        return 'day'
    return tf


def _resolve_intervals(tf: str):
    """Return (requested_tf, base_interval, resample_minutes).

    - base_interval is one supported by Upstox (1minute,30minute,1day,...)
    - resample_minutes is an int when we fetched 1minute but need to aggregate
      to a larger minute interval (e.g. 5m -> 1minute + resample 5)
    """
    tf = tf.lower().strip()
    if tf.endswith('m'):
        try:
            n = int(tf[:-1])
        except Exception:
            return tf, _map_interval(tf), None
        # Upstox supports 1minute and 30minute as minute-based bases.
        if n == 1:
            return tf, '1minute', None
        if n == 30:
            return tf, '30minute', None
        # for other minute multiples fetch 1minute and resample later
        return tf, '1minute', n
    if tf in ('1d', 'd', 'day'):
        return tf, 'day', None
    return tf, _map_interval(tf), None


def _extract_candles(obj):
    """Robust helper to extract a list of candles from various SDK response shapes."""
    if isinstance(obj, list):
        return obj
    if not isinstance(obj, dict):
        return None
    # common places
    for key in ('data', 'candles', 'result', 'payload', 'response'):
        val = obj.get(key)
        if isinstance(val, list):
            # if nested under 'data' sometimes it's {'data': {'candles': [...]}}
            if key == 'data' and isinstance(val, dict):
                nested = val.get('candles') or val.get('data')
                if isinstance(nested, list):
                    return nested
            else:
                return val
    # check nested 'data' dict specifically
    d = obj.get('data')
    if isinstance(d, dict):
        for sub in ('candles', 'ohlc', 'rows'):
            if isinstance(d.get(sub), list):
                return d.get(sub)
    return None


def _fetch_historical_chunks(api, instrument_key, interval, from_date, to_date, chunk_days=30, verbose=False):
    """Fetch historical candles in chunks (inclusive). Returns concatenated list of candles.

    from_date and to_date are date objects.
    chunk_days controls the maximum days per request to avoid 'Invalid date range'.
    """
    from datetime import timedelta
    chunks = []
    cur = from_date
    while cur <= to_date:
        end = min(cur + timedelta(days=chunk_days - 1), to_date)
        to_str = end.strftime('%Y-%m-%d')
        from_str = cur.strftime('%Y-%m-%d')
        if verbose:
            print(f"Fetching chunk {from_str} -> {to_str} (interval={interval})")
        try:
            resp = api.get_historical_candle_data1(instrument_key, interval, to_str, from_str, '2.0')
            data = resp.to_dict() if hasattr(resp, 'to_dict') else resp
            c = _extract_candles(data)
            if isinstance(c, list) and len(c) > 0:
                chunks.extend(c)
                if verbose:
                    print(f"  got {len(c)} candles")
            else:
                if verbose:
                    print("  got no candles for this chunk")
        except Exception as exc:
            # log and stop on errors for safety; caller will handle empty/partial results
            if verbose:
                print(f"  chunk request failed: {exc}")
            break
        cur = end + timedelta(days=1)
    return chunks


# Instrument mapping support (loads a large vendor JSON if available)
_INSTRUMENT_MAPPING = None


def _load_instrument_mapping() -> Optional[dict]:
    global _INSTRUMENT_MAPPING
    if _INSTRUMENT_MAPPING is not None:
        return _INSTRUMENT_MAPPING

    candidates = []
    # try a few plausible locations relative to this file and cwd
    here = Path(__file__).resolve()
    candidates.append(here.parents[6] / 'upstox-automated-trader' / 'src' / 'vendor' / 'scanners' / 'data_loader' / 'config' / 'instrument_mapping.json')
    candidates.append(here.parents[4] / 'upstox-automated-trader' / 'src' / 'vendor' / 'scanners' / 'data_loader' / 'config' / 'instrument_mapping.json')
    candidates.append(Path.cwd() / 'upstox-automated-trader' / 'src' / 'vendor' / 'scanners' / 'data_loader' / 'config' / 'instrument_mapping.json')
    candidates.append(Path.cwd() / 'src' / 'vendor' / 'scanners' / 'data_loader' / 'config' / 'instrument_mapping.json')

    for p in candidates:
        try:
            p = Path(p)
            if p.exists():
                with p.open('r', encoding='utf-8') as fh:
                    _INSTRUMENT_MAPPING = json.load(fh)
                    return _INSTRUMENT_MAPPING
        except Exception:
            continue

    # not found
    _INSTRUMENT_MAPPING = {}
    return _INSTRUMENT_MAPPING


def _map_symbol_to_instrument_key(symbol: str) -> Optional[str]:
    """Map a simple trading symbol (e.g. 'RELIANCE') to the vendor instrument_key.

    Returns instrument_key string like 'NSE_EQ|INE...' or None when not found.
    """
    if not symbol:
        return None
    # if it's already in Upstox instrument_key format (contains '|' or ':'), return as-is
    if '|' in symbol or ':' in symbol:
        return symbol

    mapping = _load_instrument_mapping() or {}
    key = symbol.upper()
    # direct key lookup
    if key in mapping:
        info = mapping.get(key, {})
        ik = info.get('instrument_key') or info.get('exchange_token')
        return ik

    # try scanning entries for trading_symbol or short_name
    for k, v in mapping.items():
        try:
            if v.get('trading_symbol', '').upper() == key:
                return v.get('instrument_key')
            if v.get('short_name') and key in v.get('short_name', '').upper():
                return v.get('instrument_key')
        except Exception:
            continue

    return None


def fetch_ohlc_sdk(symbol: str, timeframe: str = "5m", days_back: int = 30, chunk_days: int = 30, chunk_verbose: bool = False, simple_fetch: bool = True) -> pd.DataFrame:
    """Fetch OHLC using the upstox_client SDK (upstox-python-sdk==2.3.0).

    This implementation mirrors patterns used elsewhere in the workspace
    (see strategy wrappers). It expects `UPSTOX_ACCESS_TOKEN` to be set in
    the environment (or configured via sdk Configuration).
    """
    sdk = _import_sdk()
    if sdk is None:
        raise RuntimeError(f"No Upstox SDK found. Tried candidates: {', '.join(SDK_CANDIDATES)}. Install an Upstox SDK package (for example: upstox-python-sdk==2.3.0) and ensure it is importable.")

    # Access token required
    token = os.environ.get('UPSTOX_ACCESS_TOKEN')
    if not token:
        raise RuntimeError('Missing UPSTOX_ACCESS_TOKEN in environment. Set it before calling live fetches.')

    try:
        from upstox_client.rest import ApiException
    except Exception:
        ApiException = Exception

    try:
        configuration = sdk.Configuration()
        configuration.access_token = token
        api = None
        try:
            api = sdk.HistoryApi(sdk.ApiClient(configuration))
        except Exception:
            # some SDK builds accept no ApiClient arg
            api = sdk.HistoryApi()

        # determine base interval to request from Upstox and whether we need
        # to resample (e.g. requested 5m -> fetch 1minute then aggregate to 5m)
        requested_tf, interval, resample_minutes = _resolve_intervals(timeframe)

        # Map symbol to Upstox instrument key using vendor mapping if available
        mapped_symbol = _map_symbol_to_instrument_key(symbol)
        if mapped_symbol:
            instrument_key = mapped_symbol
        else:
            instrument_key = symbol

        # Decide between intra-day and historical based on days_back and interval
        from datetime import datetime, timedelta
        to_date = datetime.utcnow().date()
        from_date = to_date - timedelta(days=days_back)
        to_str = to_date.strftime('%Y-%m-%d')
        from_str = from_date.strftime('%Y-%m-%d')

        # For minute-based intervals try intra-day when days_back is very small
        # If simple_fetch is True, perform a single call to the historical endpoint
        # (mirrors vendor loader behavior). If simple_fetch is False, we use chunking
        # for large 1minute ranges to assemble full history.
        if 'minute' in interval:
            # try intra-day for very small windows
            if days_back <= 2:
                try:
                    resp = api.get_intra_day_candle_data(instrument_key, interval, '2.0')
                    data = resp.to_dict() if hasattr(resp, 'to_dict') else resp
                    candles = _extract_candles(data)
                except ApiException:
                    candles = None
            else:
                candles = None

            if not candles:
                if simple_fetch:
                    # single historical call (may be rejected for large ranges)
                    try:
                        resp = api.get_historical_candle_data1(instrument_key, interval, to_str, from_str, '2.0')
                        data = resp.to_dict() if hasattr(resp, 'to_dict') else resp
                        candles = _extract_candles(data)
                    except ApiException as e:
                        # fall back to 30minute single call
                        try:
                            resp = api.get_historical_candle_data1(instrument_key, '30minute', to_str, from_str, '2.0')
                            data = resp.to_dict() if hasattr(resp, 'to_dict') else resp
                            candles = _extract_candles(data)
                        except ApiException as e2:
                            raise RuntimeError(f'Upstox HistoryApi simple_fetch error: {e}; fallback error: {e2}')
                else:
                    # chunked historical fetch for 1minute large ranges
                    if interval == '1minute':
                        from datetime import datetime
                        to_date_dt = datetime.utcnow().date()
                        from_date_dt = to_date_dt - timedelta(days=days_back)
                        chunks = _fetch_historical_chunks(api, instrument_key, interval, from_date_dt, to_date_dt, chunk_days=chunk_days, verbose=chunk_verbose)
                        candles = chunks if chunks else None
                    # if still empty, try 30minute single call
                    if not candles:
                        try:
                            resp = api.get_historical_candle_data1(instrument_key, '30minute', to_str, from_str, '2.0')
                            data = resp.to_dict() if hasattr(resp, 'to_dict') else resp
                            candles = _extract_candles(data)
                        except ApiException as e:
                            raise RuntimeError(f'Upstox HistoryApi minute/historical error: {e}')
        else:
            # historical data
            try:
                # get_historical_candle_data1 signature: (instrument_key, interval, to_date, from_date, api_version)
                resp = api.get_historical_candle_data1(instrument_key, interval, to_str, from_str, '2.0')
                data = resp.to_dict() if hasattr(resp, 'to_dict') else resp
                # reuse extraction logic
                def _extract_candles(obj):
                    if isinstance(obj, list):
                        return obj
                    if not isinstance(obj, dict):
                        return None
                    for key in ('data', 'candles', 'result', 'payload', 'response'):
                        val = obj.get(key)
                        if isinstance(val, list):
                            if key == 'data' and isinstance(val, dict):
                                nested = val.get('candles') or val.get('data')
                                if isinstance(nested, list):
                                    return nested
                            else:
                                return val
                    d = obj.get('data')
                    if isinstance(d, dict):
                        for sub in ('candles', 'ohlc', 'rows'):
                            if isinstance(d.get(sub), list):
                                return d.get(sub)
                    return None

                candles = _extract_candles(data)
            except ApiException as e:
                raise RuntimeError(f'Upstox HistoryApi error: {e}')

        if not candles:
            raise RuntimeError('No candle data returned from Upstox')

        # candles expected to be list of lists or list of dicts
        import pandas as _pd
        if isinstance(candles, list) and len(candles) > 0 and isinstance(candles[0], list):
            # likely list of [date, open, high, low, close, volume, ...]
            df = _pd.DataFrame(candles)
            # try to map first 6 columns
            df = df.iloc[:, :6]
            df.columns = ['date', 'open', 'high', 'low', 'close', 'volume']
        elif isinstance(candles, list) and isinstance(candles[0], dict):
            df = _pd.DataFrame(candles)
            # normalize columns
            col_map = {c: c.lower() for c in df.columns}
            df.rename(columns=col_map, inplace=True)
            # ensure expected cols
            for c in ['date', 'open', 'high', 'low', 'close', 'volume']:
                if c not in df.columns:
                    df[c] = None
            df = df[['date', 'open', 'high', 'low', 'close', 'volume']]
        else:
            raise RuntimeError('Unexpected candle data format from Upstox')

        # parse date and set index
        df['date'] = _pd.to_datetime(df['date'])
        df.set_index('date', inplace=True)

        # if we fetched 1minute and the user requested e.g. 5m/15m, resample
        if resample_minutes and interval == '1minute':
            try:
                rule = f"{resample_minutes}T"
                ohlc = {
                    'open': 'first',
                    'high': 'max',
                    'low': 'min',
                    'close': 'last',
                    'volume': 'sum'
                }
                df = df.resample(rule).agg(ohlc).dropna()
            except Exception:
                # if aggregation fails, return the raw df
                pass

        return df

    except Exception:
        # re-raise so caller sees the original trace
        raise


def fetch_ohlc_rest(symbol: str, timeframe: str = "5m", days_back: int = 30) -> pd.DataFrame:
    # We intentionally do not implement arbitrary REST calls here. Use CSV
    # fallback for offline/demo runs. This function exists as a clear place
    # to implement REST calls if you have API docs.
    raise RuntimeError("REST Upstox fetch not implemented. Provide SDK or CSV fallback in config.")


def fetch_ohlc(symbol: str, timeframe: str = "5m", days_back: int = 30, **kwargs) -> pd.DataFrame:
    """Unified fetch call: try SDK then REST. Raises when neither is available."""
    # First try vendor scanners' data_loader (if present in workspace)
    try:
        # vendor scanners are located in upstox-automated-trader/src/vendor/scanners
        vendor_path = Path(__file__).resolve().parents[6] / 'upstox-automated-trader' / 'src' / 'vendor' / 'scanners'
        data_loader_path = vendor_path / 'data_loader'
        if data_loader_path.exists():
            import sys as _sys
            _sys.path.insert(0, str(data_loader_path))
            try:
                from data_loader import fetch_data_for_symbol
                csv_path = fetch_data_for_symbol(symbol, days_back)
                if csv_path and Path(csv_path).exists():
                    df = pd.read_csv(csv_path)
                    # try to normalise to expected columns
                    if 'date' in df.columns:
                        df['date'] = pd.to_datetime(df['date'])
                        df.set_index('date', inplace=True)
                    elif 'timestamp' in df.columns:
                        df['timestamp'] = pd.to_datetime(df['timestamp'])
                        df.set_index('timestamp', inplace=True)
                    return df
            except Exception:
                # fall through to SDK/REST
                pass

    except Exception:
        # ignore vendor loader errors and continue
        pass

    # Next try SDK
    try:
        return fetch_ohlc_sdk(symbol, timeframe=timeframe, days_back=days_back, **kwargs)
    except Exception:
        # Fall back to REST if someone implements it
        return fetch_ohlc_rest(symbol, timeframe=timeframe, days_back=days_back)
