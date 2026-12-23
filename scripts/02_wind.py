"""ERA5 wind at 100 m on a 1 degree grid, 2015-2024, hourly, from the Open-Meteo archive. Points already stored are skipped."""
import io
import time
from pathlib import Path

import pandas as pd
import requests

OUT = Path(__file__).resolve().parents[1] / "data/raw/era5"
OUT.mkdir(parents=True, exist_ok=True)
for lat in range(54, 59):
    for lon in range(3, 10):
        f = OUT / f"{lat}_{lon}.parquet"
        while not f.exists():
            r = requests.get("https://archive-api.open-meteo.com/v1/archive", timeout=240, params={"latitude": lat, "longitude": lon, "start_date": "2015-01-01", "end_date": "2024-12-31", "hourly": "wind_speed_100m",
                                                                                               "models": "era5", "wind_speed_unit": "ms", "timezone": "UTC", "format": "csv", "cell_selection": "nearest"})
            if r.status_code != 200:
                print(lat, lon, r.status_code, r.text[:120], flush=True)
                time.sleep(600)
                continue
            head, body = r.text.split("\n\n", 1)
            x = pd.read_csv(io.StringIO(body), index_col=0, parse_dates=True)
            assert len(x) == 87672 and x.notna().all().all()
            x.columns = ["ws"]
            x.astype("float32").to_parquet(f)
            print(lat, lon, len(r.content), round(float(x.ws.mean()), 2), flush=True)
            time.sleep(8)
