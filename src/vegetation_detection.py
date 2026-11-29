
import numpy as np
import rasterio
import pandas as pd

from config import (
    NDVI_OUTPUT,
    VEGETATION_OUTPUT,
    NDVI_THRESHOLD,
    REPORT_OUTPUT
)


def detect_vegetation():
    """Extract vegetation using an NDVI threshold."""

    # Read NDVI raster
    with rasterio.open(NDVI_OUTPUT) as src:

        ndvi_data = src.read(1, masked=True)
        ndvi = np.asarray(ndvi_data.data, dtype=np.float32)

        profile = src.profile.copy()
        transform = src.transform
        crs = src.crs

    # Identify valid NDVI pixels
    valid_mask = (
        ~np.ma.getmaskarray(ndvi_data) &
        np.isfinite(ndvi) &
        (ndvi >= -1.0) &
        (ndvi <= 1.0)
    )

    if not np.any(valid_mask):
        raise ValueError("No valid NDVI pixels available.")

    # Create vegetation mask
    # 1 = Vegetation
    # 0 = Non-vegetation
    # 255 = NoData

    vegetation_mask = np.full(
        ndvi.shape,
        255,
        dtype=np.uint8
    )

    vegetation_mask[valid_mask] = (
        ndvi[valid_mask] >= NDVI_THRESHOLD
    ).astype(np.uint8)

    # Calculate pixel statistics
    total_valid = int(np.count_nonzero(valid_mask))

    vegetation_pixels = int(
        np.count_nonzero(
            vegetation_mask[valid_mask] == 1
        )
    )

    non_vegetation_pixels = total_valid - vegetation_pixels

    vegetation_percentage = (
        vegetation_pixels / total_valid
    ) * 100

    # Calculate pixel area from geospatial transform
    pixel_area = abs(
        transform.a * transform.e -
        transform.b * transform.d
    )

    area_hectares = np.nan
    area_km2 = np.nan

    # Convert area only when CRS uses metres
    if crs and crs.is_projected:

    # EPSG:32650 is UTM Zone 50N and uses metres.
      if crs.to_epsg() is not None and 32601 <= crs.to_epsg() <= 32660:
            
            vegetation_area_m2 = (
                vegetation_pixels * pixel_area
            )

            area_hectares = vegetation_area_m2 / 10000
            area_km2 = vegetation_area_m2 / 1000000

    # Save georeferenced vegetation mask
    output_profile = profile.copy()

    output_profile.update(
        driver="GTiff",
        dtype="uint8",
        count=1,
        nodata=255,
        compress="lzw"
    )

    with rasterio.open(
        VEGETATION_OUTPUT,
        "w",
        **output_profile
    ) as dst:

        dst.write(vegetation_mask, 1)

    # Create research statistics
    report = {
        "Study_Area": "Wuhan, China",
        "Index": "NDVI",
        "Threshold": NDVI_THRESHOLD,
        "Total_Valid_Pixels": total_valid,
        "Vegetation_Pixels": vegetation_pixels,
        "Non_Vegetation_Pixels": non_vegetation_pixels,
        "Vegetation_Percentage": vegetation_percentage,
        "Pixel_Area_Map_Units_Squared": pixel_area,
        "Vegetation_Area_Hectares": area_hectares,
        "Vegetation_Area_Km2": area_km2,
        "CRS": str(crs)
    }

    pd.DataFrame([report]).to_csv(
        REPORT_OUTPUT,
        index=False
    )

    # Display results
    print("\n" + "=" * 50)
    print("EARTHINSIGHT VEGETATION DETECTION REPORT")
    print("=" * 50)

    print("Study area: Wuhan, China")
    print("NDVI threshold:", NDVI_THRESHOLD)

    print("\nPixel Statistics")
    print("Valid pixels:", total_valid)
    print("Vegetation pixels:", vegetation_pixels)
    print("Non-vegetation pixels:", non_vegetation_pixels)

    print(
        "Vegetation coverage:",
        round(vegetation_percentage, 2),
        "%"
    )

    if not np.isnan(area_hectares):
        print("Vegetation area:", round(area_hectares, 2), "hectares")
        print("Vegetation area:", round(area_km2, 4), "km2")
    else:
        print("Area calculation unavailable for this CRS.")

    print("\nSaved vegetation mask:", VEGETATION_OUTPUT)
    print("Saved research report:", REPORT_OUTPUT)

    print("\nVegetation detection completed successfully.")

    return vegetation_mask, report


if __name__ == "__main__":

    try:
        detect_vegetation()

    except Exception as error:
        print("\nVEGETATION DETECTION ERROR:")
        print(error)
