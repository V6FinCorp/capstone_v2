import importlib, traceback

try:
    sdk = importlib.import_module('upstox_client')
    print('Imported upstox_client from', getattr(sdk, '__file__', None))
    HistoryApi = getattr(sdk, 'HistoryApi', None)
    ApiClient = getattr(sdk, 'ApiClient', None)
    print('Has HistoryApi:', bool(HistoryApi))
    print('Has ApiClient:', bool(ApiClient))
    if HistoryApi:
        print('HistoryApi members:')
        print('\n'.join(sorted([n for n in dir(HistoryApi) if not n.startswith('_')]) ) )
    if ApiClient:
        print('ApiClient members:')
        print('\n'.join(sorted([n for n in dir(ApiClient) if not n.startswith('_')]) ) )
except Exception as e:
    print('ERR', type(e).__name__, e)
    traceback.print_exc()
