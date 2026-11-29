
import numpy as np
import rasterio

try:
    from .config import RED_BAND, NIR_BAND, OUTPUT_NODATA
except ImportError:
    from config import RED_BAND, NIR_BAND, OUTPUT_NODATA

FILL_VALUES = [65535]


def load_and_preprocess(
    red_path=None,
    nir_path=None,
    red_band_index=1,
    nir_band_index=1
):
    """Load and preprocess separate or multiband satellite TIFF files."""

    red_path = red_path or RED_BAND
    nir_path = nir_path or NIR_BAND

    with rasterio.open(red_path) as red_src, \
         rasterio.open(nir_path) as nir_src:

        if not 1 <= red_band_index <= red_src.count:
            raise ValueError("Invalid Red band index.")

        if not 1 <= nir_band_index <= nir_src.count:
            raise ValueError("Invalid NIR band index.")

        if red_src.shape != nir_src.shape:
            raise ValueError("Red and NIR dimensions do not match.")

        if red_src.crs != nir_src.crs:
            raise ValueError("Red and NIR CRS do not match.")

        if not red_src.transform.almost_equals(nir_src.transform):
            raise ValueError("Red and NIR transforms do not match.")

        red_data = red_src.read(red_band_index, masked=True)
        nir_data = nir_src.read(nir_band_index, masked=True)

        red = red_data.astype(np.float32).filled(np.nan)
        nir = nir_data.astype(np.float32).filled(np.nan)

        profile = red_src.profile.copy()

        red_mask = np.ma.getmaskarray(red_data)
        nir_mask = np.ma.getmaskarray(nir_data)

    valid_mask = (
        np.isfinite(red) &
        np.isfinite(nir) &
        ~red_mask &
        ~nir_mask
    )

    for fill_value in FILL_VALUES:
        valid_mask &= (red != fill_value)
        valid_mask &= (nir != fill_value)

    valid_mask &= (red + nir) > 0

    total_pixels = red.size
    valid_pixels = int(np.count_nonzero(valid_mask))
    invalid_pixels = total_pixels - valid_pixels

    if valid_pixels == 0:
        raise ValueError("No valid satellite pixels found.")

    red[~valid_mask] = OUTPUT_NODATA
    nir[~valid_mask] = OUTPUT_NODATA

    print("\n" + "=" * 50)
    print("SATELLITE PREPROCESSING REPORT")
    print("=" * 50)

    print("Red file:", red_path)
    print("NIR file:", nir_path)
    print("Red band:", red_band_index)
    print("NIR band:", nir_band_index)
    print("Raster dimensions:", red.shape)
    print("CRS:", profile["crs"])
    print("Total pixels:", total_pixels)
    print("Valid pixels:", valid_pixels)
    print("Invalid pixels:", invalid_pixels)

    print(
        "Valid pixel percentage:",
        round(valid_pixels / total_pixels * 100, 2),
        "%"
    )

    print("Fill values excluded:", FILL_VALUES)
    print("Preprocessing completed successfully.")

    return red, nir, valid_mask, profile


if __name__ == "__main__":
    try:
        red, nir, valid_mask, profile = load_and_preprocess()

        print("\nFinal preprocessing verification:")
        print("Red array:", red.shape, red.dtype)
        print("NIR array:", nir.shape, nir.dtype)
        print("Valid mask:", valid_mask.shape)
        print("Ready for spectral analysis.")

    except Exception as error:
        print("\nPREPROCESSING ERROR:")
        print(error)
