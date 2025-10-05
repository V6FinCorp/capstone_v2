import importlib, traceback

try:
    m = importlib.import_module('upstox_client')
    print('OK', getattr(m, '__file__', None))
    names = [n for n in dir(m) if not n.startswith('_')]
    print('TOP_NAMES:', names[:80])
except Exception as e:
    print('ERR', type(e).__name__, e)
    traceback.print_exc()
