
import numpy as np
import rasterio

from config import (
    NDVI_OUTPUT,
    SAVI_OUTPUT,
    OUTPUT_NODATA,
    SAVI_L
)

from preprocessing import load_and_preprocess


def calculate_ndvi(red, nir, valid_mask):
    """Calculate Normalized Difference Vegetation Index."""

    denominator = nir + red

    ndvi = np.full(
        red.shape,
        OUTPUT_NODATA,
        dtype=np.float32
    )

    valid = valid_mask & (denominator > 0)

    ndvi[valid] = (
        (nir[valid] - red[valid]) /
        denominator[valid]
    )

    return ndvi


def calculate_savi(red, nir, valid_mask, L=SAVI_L):
    """Calculate Soil Adjusted Vegetation Index."""

    denominator = nir + red + L

    savi = np.full(
        red.shape,
        OUTPUT_NODATA,
        dtype=np.float32
    )

    valid = valid_mask & (denominator > 0)

    savi[valid] = (
        ((nir[valid] - red[valid]) * (1 + L)) /
        denominator[valid]
    )

    return savi


def save_index(index, output_path, profile):
    """Save spectral index as georeferenced GeoTIFF."""

    output_profile = profile.copy()

    output_profile.update(
        driver="GTiff",
        dtype="float32",
        count=1,
        nodata=OUTPUT_NODATA,
        compress="lzw"
    )

    with rasterio.open(
        output_path,
        "w",
        **output_profile
    ) as dst:

        dst.write(index.astype(np.float32), 1)

    print("Saved:", output_path)


def analyze_spectral_indices():
    """Run spectral analysis on Sentinel-2 imagery."""

    red, nir, valid_mask, profile = load_and_preprocess()

    ndvi = calculate_ndvi(red, nir, valid_mask)

    savi = calculate_savi(
        red,
        nir,
        valid_mask
    )

    save_index(ndvi, NDVI_OUTPUT, profile)
    save_index(savi, SAVI_OUTPUT, profile)

    valid_ndvi = ndvi[valid_mask]
    valid_savi = savi[valid_mask]

    print("\n" + "=" * 50)
    print("SPECTRAL ANALYSIS REPORT")
    print("=" * 50)

    print("\nNDVI Statistics")
    print("Minimum:", float(np.min(valid_ndvi)))
    print("Maximum:", float(np.max(valid_ndvi)))
    print("Mean:", float(np.mean(valid_ndvi)))

    print("\nSAVI Statistics")
    print("Minimum:", float(np.min(valid_savi)))
    print("Maximum:", float(np.max(valid_savi)))
    print("Mean:", float(np.mean(valid_savi)))

    print("\nSpectral analysis completed successfully.")

    return ndvi, savi, valid_mask


if __name__ == "__main__":

    try:
        analyze_spectral_indices()

    except Exception as error:
        print("\nSPECTRAL ANALYSIS ERROR:")
        print(error)
