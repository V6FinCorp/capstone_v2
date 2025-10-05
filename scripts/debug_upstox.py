import os
import importlib
import traceback

print('cwd:', os.getcwd())
print('PYTHONPATH=', os.environ.get('PYTHONPATH'))
print('UPSTOX_ACCESS_TOKEN present:', bool(os.getenv('UPSTOX_ACCESS_TOKEN')))

try:
    # import our adapter module by path to avoid package import issues
    from importlib import util
    adapter_path = os.path.join(os.getcwd(), 'capstone_v2', 'src', 'data', 'upstox_client.py')
    spec = util.spec_from_file_location('capstone_adapter', adapter_path)
    adapter = util.module_from_spec(spec)
    spec.loader.exec_module(adapter)
    imp = getattr(adapter, '_import_sdk', None)
    if imp is None:
        print('Adapter _import_sdk not found')
    else:
        mod = imp()
        if mod is None:
            print('Adapter did not find any Upstox SDK candidates')
        else:
            print('Adapter imported module', getattr(mod, '__name__', None), 'from', getattr(mod, '__file__', None))
            print('Detected SDK candidate name:', getattr(mod, '__upstox_module_name__', None))
            print('Top-level names (first 50):', [n for n in dir(mod) if not n.startswith('_')][:50])
except Exception as e:
    print('Adapter import/check failed:', type(e).__name__, e)
    traceback.print_exc()
