import os
import pandas as pd
from typing import List, Dict, Optional

from .upstox_client import fetch_ohlc as fetch_ohlc_adapter


def fetch_ohlc(symbol: str, timeframe: str = "5m", days_back: int = 30) -> pd.DataFrame:
    """Fetch OHLC via adapter. Adapter will raise a clear error if SDK/rest not implemented.

    Keep this wrapper so callers don't need to know whether SDK or REST is used.
    """
    return fetch_ohlc_adapter(symbol, timeframe=timeframe, days_back=days_back)
