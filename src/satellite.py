
import rasterio
import numpy as np

from config import RED_BAND, NIR_BAND, validate_input_bands


def inspect_band(file_path, band_name):
    """Inspect satellite raster metadata and pixel information."""

    print("\n" + "=" * 50)
    print(f"INSPECTING {band_name}")
    print("=" * 50)

    with rasterio.open(file_path) as src:

        image = src.read(1, masked=True)

        print("File:", file_path.name)
        print("Width:", src.width)
        print("Height:", src.height)
        print("CRS:", src.crs)
        print("Resolution:", src.res)
        print("Data type:", src.dtypes[0])
        print("NoData:", src.nodata)
        print("Bounds:", src.bounds)

        valid = image.compressed()

        if valid.size == 0:
            raise ValueError(f"{band_name} contains no valid pixels.")

        print("Valid pixels:", valid.size)
        print("Minimum:", float(np.min(valid)))
        print("Maximum:", float(np.max(valid)))
        print("Mean:", float(np.mean(valid)))

        return {
            "data": image,
            "profile": src.profile.copy(),
            "transform": src.transform,
            "crs": src.crs,
            "bounds": src.bounds,
            "shape": image.shape
        }


def load_satellite_bands():
    """Load Red and NIR bands and verify spatial compatibility."""

    validate_input_bands()

    red = inspect_band(RED_BAND, "B04 RED")
    nir = inspect_band(NIR_BAND, "B08 NIR")

    if red["shape"] != nir["shape"]:
        raise ValueError(
            "Red and NIR dimensions do not match. "
            "Band alignment is required."
        )

    if red["crs"] != nir["crs"]:
        raise ValueError(
            "Red and NIR CRS do not match. "
            "Reprojection is required."
        )

    if not red["transform"].almost_equals(nir["transform"]):
        raise ValueError(
            "Red and NIR geospatial transforms do not match. "
            "Band alignment is required."
        )

    print("\n" + "=" * 50)
    print("SATELLITE DATA LOADED SUCCESSFULLY")
    print("=" * 50)

    return red, nir


if __name__ == "__main__":

    try:
        red_band, nir_band = load_satellite_bands()

        print("\nFinal raster shape:", red_band["shape"])
        print("Spatial reference:", red_band["crs"])
        print("Both bands are spatially compatible.")

    except Exception as error:
        print("\nSATELLITE LOADING ERROR:")
        print(error)
