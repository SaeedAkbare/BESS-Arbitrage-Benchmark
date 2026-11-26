import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import numpy as np
import pandas as pd


def validate_prices(frame):
    required = {"timestamp", "duration_hours", "price_eur_mwh"}
    if not required <= set(frame.columns) or frame.empty:
        raise ValueError("Nonempty timestamp/duration/price table required")
    df = frame.copy()
    # Reject naive strings instead of silently assigning UTC.
    if any(pd.Timestamp(t).tzinfo is None for t in df.timestamp):
        raise ValueError("Every timestamp must have an explicit timezone")
    df["timestamp"] = pd.to_datetime(df.timestamp, utc=True)
    if not df.timestamp.is_monotonic_increasing or df.timestamp.duplicated().any():
        raise ValueError("Timestamps must be strictly increasing and unique")
    values = df[["duration_hours", "price_eur_mwh"]].to_numpy(float)
    if not np.isfinite(values).all() or (values[:, 0] <= 0).any():
        raise ValueError("Invalid prices or durations")
    actual = np.diff(df.timestamp.astype("int64"))/3.6e12
    if not np.allclose(actual, values[:-1, 0], atol=1e-9, rtol=0):
        raise ValueError("Gap, overlap or interval-duration mismatch")
    return df.reset_index(drop=True)


def download(directory, start="2024-03-24T00:00Z", end="2024-04-07T00:00Z"):
    """DE-LU hourly historical slice, UTC half-open range; no gap interpolation."""
    begin, stop = pd.Timestamp(start), pd.Timestamp(end)
    if begin.tzinfo is None or stop.tzinfo is None or stop <= begin:
        raise ValueError("Explicit timezone and increasing bounds required")
    url = "https://api.energy-charts.info/price?" + urlencode({
        "bzn": "DE-LU", "start": int(begin.timestamp()), "end": int(stop.timestamp())})
    with urlopen(url, timeout=90) as response:
        raw = response.read()
    payload = json.loads(raw)
    license_info = payload["license_info"]
    if "CC BY 4.0" not in license_info:
        raise ValueError("Unexpected license: no data written; review redistribution terms")
    if payload["unit"].replace(" ", "") != "EUR/MWh":
        raise ValueError("Unexpected price unit")
    df = pd.DataFrame({"timestamp": pd.to_datetime(payload["unix_seconds"], unit="s", utc=True),
                       "price_eur_mwh": payload["price"]})
    df = df[(df.timestamp >= begin) & (df.timestamp < stop)].copy()
    # This importer deliberately supports historical hourly data only. Do not infer
    # a missing hour as a longer settlement interval.
    df["duration_hours"] = 1.0
    df = validate_prices(df)
    if df.timestamp.iloc[0] != begin or df.timestamp.iloc[-1]+pd.Timedelta(hours=1) != stop:
        raise ValueError("Response does not cover requested half-open interval")
    target = Path(directory)
    target.mkdir(parents=True, exist_ok=True)
    (target/"raw.json").write_bytes(raw)
    df.to_csv(target/"prices.csv", index=False)
    metadata = dict(source="Fraunhofer ISE Energy-Charts / Bundesnetzagentur SMARD",
                    url=url, market="DE-LU day-ahead", timezone="UTC", market_timezone="Europe/Berlin",
                    unit=payload["unit"], license_info=license_info, start=start, end_exclusive=end,
                    retrieved_at=datetime.now(timezone.utc).isoformat(), rows=len(df),
                    raw_sha256=hashlib.sha256(raw).hexdigest(),
                    transformation="UTC half-open filter; explicit historical hourly intervals; no imputation")
    (target/"metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return df


def read_prices(path):
    return validate_prices(pd.read_csv(path))
