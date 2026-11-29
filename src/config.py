
from pathlib import Path

# EARTHINSIGHT - CENTRAL CONFIGURATION

# Project root directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Data directories
DATA_DIR = BASE_DIR / "data"
SENTINEL_DIR = DATA_DIR / "sentinel"
EUROSAT_DIR = DATA_DIR / "eurosat"

# Upload directory
UPLOAD_DIR = BASE_DIR / "uploads"

# Model directory
MODEL_DIR = BASE_DIR / "models"

# Output directory
OUTPUT_DIR = BASE_DIR / "outputs"

# Supported upload formats
ALLOWED_EXTENSIONS = {".tif", ".tiff"}
MAX_UPLOAD_SIZE = 500 * 1024 * 1024

# Sentinel-2 input bands
RED_BAND = SENTINEL_DIR / "B04_red.tiff"
NIR_BAND = SENTINEL_DIR / "B08_nir.tiff"
SCL_BAND = SENTINEL_DIR / "SCL.tiff"

# Output files
NDVI_OUTPUT = OUTPUT_DIR / "ndvi_map.tiff"
NDWI_OUTPUT = OUTPUT_DIR / "ndwi_map.tiff"
SAVI_OUTPUT = OUTPUT_DIR / "savi_map.tiff"
VEGETATION_OUTPUT = OUTPUT_DIR / "vegetation_mask.tiff"

NDVI_PREVIEW = OUTPUT_DIR / "ndvi_preview.png"
VEGETATION_PREVIEW = OUTPUT_DIR / "vegetation_preview.png"

REPORT_OUTPUT = OUTPUT_DIR / "research_report.csv"

# Machine learning model
RANDOM_FOREST_MODEL = MODEL_DIR / "random_forest.joblib"

# Study area metadata
STUDY_AREA = "Wuhan, China"
SATELLITE = "Sentinel-2"
PRODUCT_LEVEL = "Level-2A"

# Analysis settings
NDVI_THRESHOLD = 0.30
SAVI_L = 0.5

# Raster settings
OUTPUT_NODATA = -9999.0
OUTPUT_DTYPE = "float32"

# Create required directories if missing
for directory in [
    SENTINEL_DIR,
    EUROSAT_DIR,
    UPLOAD_DIR,
    MODEL_DIR,
    OUTPUT_DIR
]:
    directory.mkdir(parents=True, exist_ok=True)


def validate_input_bands():
    """Check whether required Sentinel-2 bands exist."""

    missing = []

    for band in [RED_BAND, NIR_BAND]:
        if not band.exists():
            missing.append(str(band))

    if missing:
        raise FileNotFoundError(
            "Required satellite bands are missing:\n"
            + "\n".join(missing)
        )

    return True


if __name__ == "__main__":
    print("EARTHINSIGHT CONFIGURATION")
    print("--------------------------")
    print("Project:", BASE_DIR)
    print("Study area:", STUDY_AREA)
    print("Satellite:", SATELLITE)
    print("NDVI threshold:", NDVI_THRESHOLD)
    print("Upload directory:", UPLOAD_DIR)
    print("Allowed formats:", ALLOWED_EXTENSIONS)
    print("Maximum upload size:", MAX_UPLOAD_SIZE // (1024 * 1024), "MB")
    print("Input bands:")
    print("Red:", RED_BAND)
    print("NIR:", NIR_BAND)
    print("Configuration loaded successfully.")
