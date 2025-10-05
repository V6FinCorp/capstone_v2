import os
import sys
import traceback
from pathlib import Path

# ensure workspace root is on sys.path so package imports work when run as script
root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))

from capstone_v2.src.data import upstox_client as u

sdk = u._import_sdk()
if sdk is None:
    print('No SDK found')
    raise SystemExit(1)

token = os.environ.get('UPSTOX_ACCESS_TOKEN')
if not token:
    print('Missing UPSTOX_ACCESS_TOKEN')
    raise SystemExit(1)

conf = sdk.Configuration()
conf.access_token = token
try:
    api = sdk.HistoryApi(sdk.ApiClient(conf))
except Exception:
    api = sdk.HistoryApi()

instrument = u._map_symbol_to_instrument_key('RELIANCE')
interval = '1minute'

print('instrument:', instrument)
print('interval:', interval)

try:
    resp = api.get_intra_day_candle_data(instrument, interval, '2.0')
    print('resp type:', type(resp))
    try:
        print('resp.to_dict():')
        d = resp.to_dict()
        import json
        print(json.dumps(d, indent=2)[:4000])
    except Exception:
        print('resp repr:', repr(resp))
except Exception as e:
    print('Exception:')
    traceback.print_exc()
    # print attributes
    for attr in ('body', 'status', 'status_code'):
        if hasattr(e, attr):
            print(attr, getattr(e, attr))

print('\nDone')
