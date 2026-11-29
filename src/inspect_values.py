
import rasterio
import numpy as np
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data" / "sentinel"

files = {
    "B04 RED": DATA / "B04_red.tiff",
    "B08 NIR": DATA / "B08_nir.tiff"
}

for name, path in files.items():

    print("\n" + "=" * 50)
    print("PIXEL VALUE ANALYSIS:", name)
    print("=" * 50)

    with rasterio.open(path) as src:
        data = src.read(1)

    values = data.astype(np.float64).ravel()

    print("Total pixels:", values.size)
    print("Zero pixels:", np.sum(values == 0))
    print("65535 pixels:", np.sum(values == 65535))

    print("\nPercentiles:")

    for p in [0, 1, 5, 25, 50, 75, 95, 99, 100]:
        print(f"{p}%:", np.percentile(values, p))

    print("\nUnique values (first 20):")
    print(np.unique(data)[:20])
