import os, traceback
from importlib import util

adapter_path = os.path.join(os.getcwd(), 'capstone_v2', 'src', 'data', 'upstox_client.py')
spec = util.spec_from_file_location('capstone_adapter', adapter_path)
adapter = util.module_from_spec(spec)
spec.loader.exec_module(adapter)

try:
    df = adapter.fetch_ohlc_sdk('RELIANCE', timeframe='5m', days_back=2)
    print('FETCH OK', df.head())
except Exception as e:
    print('FETCH ERROR', type(e).__name__, e)
    traceback.print_exc()
