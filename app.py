
from flask import Flask, render_template, request, jsonify, send_from_directory
from pathlib import Path
from werkzeug.utils import secure_filename
from rasterio.warp import transform
from urllib.parse import quote, urlparse
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from datetime import datetime, timezone
import rasterio
import numpy as np
import requests
import uuid
import re
import os
import matplotlib.pyplot as plt
import sqlite3
import json
import csv
import io
import joblib
from PIL import Image
from matplotlib.backends.backend_pdf import PdfPages

try:
    from geopy.geocoders import Nominatim
except ImportError:
    Nominatim = None


# #
# APPLICATION CONFIGURATION
# #

BASE_DIR = Path(__file__).resolve().parent

UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"
CDSE_DIR = UPLOAD_DIR / "copernicus"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
CDSE_DIR.mkdir(parents=True, exist_ok=True)

DB_FILE = BASE_DIR / "earthinsight.db"

ALLOWED_EXTENSIONS = {".tif", ".tiff", ".jp2"}

NDVI_FILE = OUTPUT_DIR / "uploaded_ndvi_map.tiff"
SAVI_FILE = OUTPUT_DIR / "uploaded_savi_map.tiff"
VEGETATION_FILE = OUTPUT_DIR / "uploaded_vegetation_mask.tiff"

NDVI_PREVIEW = OUTPUT_DIR / "uploaded_ndvi_preview.png"
SAVI_PREVIEW = OUTPUT_DIR / "uploaded_savi_preview.png"
VEGETATION_PREVIEW = OUTPUT_DIR / "uploaded_vegetation_preview.png"

MODEL_FILE = BASE_DIR / "models" / "random_forest.joblib"

CLASSIFICATION_UPLOAD_DIR = UPLOAD_DIR / "classification"
CLASSIFICATION_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

LATEST_ANALYSIS = None

STAC_SEARCH_URL = "https://stac.dataspace.copernicus.eu/v1/search"

CDSE_TOKEN_URL = (
    "https://identity.dataspace.copernicus.eu/auth/realms/"
    "CDSE/protocol/openid-connect/token"
)

ODATA_URL = "https://catalogue.dataspace.copernicus.eu/odata/v1"
DOWNLOAD_URL = "https://download.dataspace.copernicus.eu/odata/v1"

app = Flask(
    __name__,
    template_folder="interface",
    static_folder="interface",
    static_url_path="/interface"
)

app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024


# #
# DATABASE
# #

def init_history_db():
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS analysis_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT,
                source TEXT,
                scene_id TEXT,
                location TEXT,
                metadata TEXT,
                processing TEXT,
                ndvi TEXT,
                savi TEXT,
                vegetation TEXT,
                outputs TEXT
            )
        """)


init_history_db()


# #
# HTTP SESSION
# #

def create_retry_session():
    retry_strategy = Retry(
        total=5,
        connect=5,
        read=5,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET", "HEAD"],
        raise_on_status=False
    )

    session = requests.Session()

    adapter = HTTPAdapter(
        max_retries=retry_strategy,
        pool_connections=5,
        pool_maxsize=5
    )

    session.mount("https://", adapter)
    return session


# #
# FILE VALIDATION
# #

def allowed_file(filename):
    return Path(filename).suffix.lower() in ALLOWED_EXTENSIONS


def identify_separate_bands(files):
    red_file = None
    nir_file = None

    for file in files:
        name = file.filename.lower()

        if re.search(r"b04|red", name):
            red_file = file

        if re.search(r"b08|nir", name):
            nir_file = file

    if not red_file or not nir_file:
        raise ValueError(
            "For separate TIFF uploads, filenames must identify "
            "B04/Red and B08/NIR bands."
        )

    if red_file is nir_file:
        raise ValueError("Red and NIR must be separate files.")

    return red_file, nir_file


# #
# LOCATION SERVICES
# #

def get_location(latitude, longitude):
    location = {
        "latitude": round(latitude, 6),
        "longitude": round(longitude, 6),
        "city": None,
        "state": None,
        "country": None,
        "name": "Location identified by coordinates"
    }

    if Nominatim is None:
        location["message"] = "Install geopy for city and country detection."
        return location

    try:
        geolocator = Nominatim(
            user_agent="EarthInsight_Satellite_Research"
        )

        result = geolocator.reverse(
            (latitude, longitude),
            exactly_one=True,
            language="en",
            timeout=8
        )

        if result:
            address = result.raw.get("address", {})

            location["city"] = (
                address.get("city")
                or address.get("town")
                or address.get("village")
                or address.get("municipality")
            )

            location["state"] = (
                address.get("state")
                or address.get("province")
            )

            location["country"] = address.get("country")

            parts = [
                location["city"],
                location["state"],
                location["country"]
            ]

            location["name"] = ", ".join(
                dict.fromkeys(part for part in parts if part)
            ) or location["name"]

    except Exception:
        app.logger.exception("Reverse geocoding unavailable.")

        location["message"] = (
            "Reverse geocoding unavailable. Coordinates are available."
        )

    return location


def geocode_search_location(place):
    if Nominatim is None:
        raise ValueError(
            "Geopy is not installed. Add geopy to requirements.txt."
        )

    try:
        geolocator = Nominatim(
            user_agent="EarthInsight_Satellite_Search"
        )

        result = geolocator.geocode(
            place,
            exactly_one=True,
            timeout=10
        )

    except Exception as error:
        app.logger.exception("Location geocoding failed.")
        raise ValueError(
            "Location service is temporarily unavailable. Try again."
        ) from error

    if not result:
        raise ValueError(
            "Location not found. Try a city or region name."
        )

    return {
        "name": result.address,
        "latitude": float(result.latitude),
        "longitude": float(result.longitude)
    }


# #
# SENTINEL-2 STAC SEARCH
# #

def search_sentinel2(location, start_date, end_date, cloud_cover):
    place = geocode_search_location(location)

    latitude = place["latitude"]
    longitude = place["longitude"]

    lat_delta = 10 / 111.0
    lon_delta = 10 / (
        111.0 * max(abs(np.cos(np.radians(latitude))), 0.01)
    )

    bbox = [
        longitude - lon_delta,
        latitude - lat_delta,
        longitude + lon_delta,
        latitude + lat_delta
    ]

    payload = {
        "collections": ["sentinel-2-l2a"],
        "bbox": bbox,
        "datetime": (
            f"{start_date}T00:00:00Z/"
            f"{end_date}T23:59:59Z"
        ),
        "query": {
            "eo:cloud_cover": {
                "lte": cloud_cover
            }
        },
        "limit": 20,
        "sortby": [
            {
                "field": "properties.datetime",
                "direction": "desc"
            }
        ]
    }

    session = create_retry_session()

    try:
        response = session.post(
            STAC_SEARCH_URL,
            json=payload,
            headers={
                "Accept": "application/geo+json",
                "Content-Type": "application/json"
            },
            timeout=(20, 60)
        )

        response.raise_for_status()
        catalogue = response.json()

    finally:
        session.close()

    results = []

    for item in catalogue.get("features", []):
        properties = item.get("properties", {})
        assets = item.get("assets", {})

        results.append({
            "id": item.get("id"),
            "date": properties.get("datetime"),
            "cloud_cover": properties.get("eo:cloud_cover"),
            "platform": properties.get("platform"),
            "constellation": properties.get("constellation"),
            "instrument": properties.get("instruments"),
            "tile": properties.get("s2:mgrs_tile"),
            "product_type": properties.get("product:type"),
            "assets": list(assets.keys()),
            "bbox": item.get("bbox"),
            "collection": item.get("collection")
        })

    return {
        "location": place,
        "search_bbox": bbox,
        "total_results": len(results),
        "results": results
    }


# #
# COPERNICUS AUTHENTICATION
# #

def get_cdse_token():
    username = os.environ.get("CDSE_USERNAME")
    password = os.environ.get("CDSE_PASSWORD")

    if not username or not password:
        raise ValueError(
            "Copernicus credentials are missing. "
            "Set CDSE_USERNAME and CDSE_PASSWORD environment variables."
        )

    response = requests.post(
        CDSE_TOKEN_URL,
        data={
            "grant_type": "password",
            "client_id": "cdse-public",
            "username": username,
            "password": password
        },
        timeout=30
    )

    if not response.ok:
        app.logger.error(
            "Copernicus authentication failed. HTTP status: %s",
            response.status_code
        )

        raise ValueError(
            f"Copernicus authentication failed: HTTP {response.status_code}"
        )

    try:
        data = response.json()
    except ValueError as error:
        raise ValueError(
            "Copernicus returned an invalid authentication response."
        ) from error

    token = data.get("access_token")

    if not token:
        raise ValueError(
            "Copernicus authentication token was not returned."
        )

    return token


# #
# FIND COPERNICUS PRODUCT
# #

def find_cdse_product(scene_id, token):
    product_name = scene_id

    if not product_name.endswith(".SAFE"):
        product_name += ".SAFE"

    response = requests.get(
        f"{ODATA_URL}/Products",
        params={
            "$filter": f"Name eq '{product_name}'",
            "$select": "Id,Name,ContentLength"
        },
        headers={
            "Authorization": f"Bearer {token}"
        },
        timeout=30
    )

    response.raise_for_status()

    products = response.json().get("value", [])

    if not products:
        raise ValueError(
            "The selected scene was not found in the Copernicus "
            "download catalogue."
        )

    return products[0]


# #
# VALIDATE COPERNICUS URL
# #

def validate_cdse_url(url):
    parsed = urlparse(url)
    hostname = parsed.hostname or ""

    valid_host = (
        hostname == "dataspace.copernicus.eu"
        or hostname.endswith(".dataspace.copernicus.eu")
    )

    if parsed.scheme != "https" or not valid_host:
        raise ValueError("Unexpected Copernicus download URL.")

    return url


# #
# FIND B04 AND B08 IN ONE PRODUCT TREE SCAN
# #

def find_product_bands(product_id, token):
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json"
    }

    session = create_retry_session()

    root_url = f"{DOWNLOAD_URL}/Products({product_id})/Nodes"

    skip_folders = {
        "QI_DATA",
        "AUX_DATA",
        "HTML",
        "rep_info",
        "DATASTRIP"
    }

    required_bands = {
        "_B04_10m.jp2": None,
        "_B08_10m.jp2": None
    }

    try:
        app.logger.info("Searching for B04 and B08 in product tree.")

        response = session.get(
            root_url,
            headers=headers,
            timeout=(20, 60)
        )

        response.raise_for_status()

        root_nodes = response.json().get("result", [])

        if not root_nodes:
            raise ValueError("Copernicus product directory is empty.")

        stack = []

        for node in root_nodes:
            folder_name = node.get("Name", "")
            child_url = node.get("Nodes", {}).get("uri")

            if child_url and folder_name not in skip_folders:
                stack.append((child_url, folder_name))

        visited = set()

        while stack:
            folder_url, folder_name = stack.pop()

            if folder_url in visited:
                continue

            visited.add(folder_url)

            if folder_name in skip_folders:
                continue

            app.logger.info(
                "Checking product folder %s: %s",
                len(visited),
                folder_name
            )

            try:
                response = session.get(
                    folder_url,
                    headers=headers,
                    timeout=(20, 60)
                )

                response.raise_for_status()
                nodes = response.json().get("result", [])

            except requests.RequestException:
                app.logger.exception(
                    "Skipping unavailable folder: %s",
                    folder_name
                )
                continue

            child_folders = []

            for node in nodes:
                name = node.get("Name", "")
                child_url = node.get("Nodes", {}).get("uri")

                for band_suffix in required_bands:
                    if name.lower().endswith(band_suffix.lower()):
                        required_bands[band_suffix] = (
                            folder_url,
                            name
                        )

                        app.logger.info("Found requested band: %s", name)

                if (
                    child_url
                    and name not in skip_folders
                    and not name.lower().endswith(".jp2")
                ):
                    child_folders.append((child_url, name))

            def folder_priority(item):
                name = item[1]

                if name == "R10m":
                    return 2
                if name == "IMG_DATA":
                    return 1

                return 0

            child_folders.sort(key=folder_priority)
            stack.extend(child_folders)

            if all(required_bands.values()):
                break

        missing = [
            band
            for band, result in required_bands.items()
            if result is None
        ]

        if missing:
            raise ValueError(
                "Required Sentinel-2 bands were not found: "
                + ", ".join(missing)
            )

        red_folder, red_name = required_bands["_B04_10m.jp2"]
        nir_folder, nir_name = required_bands["_B08_10m.jp2"]

        if red_folder.rstrip("/") != nir_folder.rstrip("/"):
            raise ValueError(
                "B04 and B08 were found in different product folders."
            )

        app.logger.info(
            "Both bands found in the same folder: %s",
            red_folder
        )

        return red_folder, red_name, nir_name

    finally:
        session.close()


# #
# DOWNLOAD ONE BAND FILE WITH RESUME SUPPORT
# #

def download_cdse_band(
    product_id,
    token,
    folder_url,
    filename,
    destination
):
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "*/*",
        "Connection": "close"
    }

    encoded_name = quote(filename, safe="")
    folder_url = folder_url.rstrip("/")

    download_url = f"{folder_url}({encoded_name})/$value"
    download_url = validate_cdse_url(download_url)

    session = create_retry_session()

    max_attempts = 5
    total_size = 0

    try:
        app.logger.info("Starting resumable download: %s", filename)

        # Get remote file size
        try:
            head_response = session.head(
                download_url,
                headers=headers,
                timeout=(30, 60),
                allow_redirects=True
            )

            head_response.raise_for_status()

            total_size = int(
                head_response.headers.get("Content-Length", 0)
            )

            head_response.close()

            app.logger.info(
                "Remote file size: %.2f MB",
                total_size / (1024 * 1024)
            )

        except Exception:
            app.logger.warning(
                "HEAD request unavailable. "
                "File size will be checked during download."
            )

        # Check existing file
        if destination.exists():
            existing_size = destination.stat().st_size

            if total_size > 0 and existing_size == total_size:
                app.logger.info(
                    "File already complete: %s",
                    filename
                )
                return existing_size

            if total_size > 0 and existing_size > total_size:
                destination.unlink()

        # Download / resume loop
        for attempt in range(1, max_attempts + 1):

            downloaded = (
                destination.stat().st_size
                if destination.exists()
                else 0
            )

            request_headers = headers.copy()

            if downloaded > 0:
                request_headers["Range"] = f"bytes={downloaded}-"

            app.logger.info(
                "Download attempt %s/%s from %.2f MB",
                attempt,
                max_attempts,
                downloaded / (1024 * 1024)
            )

            try:
                with session.get(
                    download_url,
                    headers=request_headers,
                    stream=True,
                    timeout=(30, 180),
                    allow_redirects=True
                ) as response:

                    if response.status_code == 416:
                        content_range = response.headers.get(
                            "Content-Range", ""
                        )

                        if content_range.startswith("bytes */"):
                            remote_size = int(
                                content_range.split("/")[-1]
                            )

                            if downloaded == remote_size:
                                return downloaded

                        raise ValueError(
                            "Invalid range response from server."
                        )

                    response.raise_for_status()

                    if downloaded > 0:
                        if response.status_code != 206:
                            raise ValueError(
                                "Server did not support resume. "
                                "Partial file preserved."
                            )

                        content_range = response.headers.get(
                            "Content-Range", ""
                        )

                        if not content_range.startswith(
                            f"bytes {downloaded}-"
                        ):
                            raise ValueError(
                                "Server returned an unexpected byte range."
                            )

                        if "/" in content_range:
                            remote_total = int(
                                content_range.split("/")[-1]
                            )

                            if total_size == 0:
                                total_size = remote_total

                    else:
                        if response.status_code != 200:
                            raise ValueError(
                                "Unexpected initial download response."
                            )

                        if total_size == 0:
                            total_size = int(
                                response.headers.get("Content-Length", 0)
                            )

                    file_mode = "ab" if downloaded > 0 else "wb"

                    with open(destination, file_mode) as output:
                        for chunk in response.iter_content(
                            chunk_size=1024 * 1024
                        ):
                            if not chunk:
                                continue

                            output.write(chunk)
                            output.flush()

                            current_size = destination.stat().st_size

                            app.logger.info(
                                "Downloaded %s: %.2f MB",
                                filename,
                                current_size / (1024 * 1024)
                            )

                final_size = destination.stat().st_size

                if total_size and final_size != total_size:
                    raise ConnectionError(
                        f"Incomplete file: {final_size} "
                        f"of {total_size} bytes."
                    )

                if final_size == 0:
                    raise ValueError("Downloaded file is empty.")

                app.logger.info(
                    "Band downloaded successfully: %s (%.2f MB)",
                    filename,
                    final_size / (1024 * 1024)
                )

                return final_size

            except ValueError:
                app.logger.exception(
                    "Download validation failed: %s",
                    filename
                )
                raise

            except Exception:
                app.logger.exception(
                    "Download attempt %s failed: %s",
                    attempt,
                    filename
                )

                if attempt == max_attempts:
                    app.logger.error(
                        "All download attempts failed. "
                        "Partial file preserved: %s",
                        filename
                    )
                    raise

        raise RuntimeError(f"Could not complete download: {filename}")

    finally:
        session.close()


# #
# DOWNLOAD BOTH SENTINEL-2 BANDS
# #

def download_sentinel2_bands(scene_id):
    app.logger.info("Starting Copernicus authentication.")

    token = get_cdse_token()

    app.logger.info("Copernicus authentication successful.")

    product = find_cdse_product(scene_id, token)
    product_id = product["Id"]

    app.logger.info("Product identified: %s", product_id)

    red_folder, red_name, nir_name = find_product_bands(
        product_id,
        token
    )

    # Use scene-specific filenames.
    # This prevents mixing bands from different satellite scenes.

    safe_scene_id = re.sub(
        r"[^A-Za-z0-9_-]",
        "_",
        scene_id
    )

    red_path = CDSE_DIR / f"{safe_scene_id}_B04_10m.jp2"
    nir_path = CDSE_DIR / f"{safe_scene_id}_B08_10m.jp2"

    # Download or resume B04
    red_size = download_cdse_band(
        product_id,
        token,
        red_folder,
        red_name,
        red_path
    )

    # Download or resume B08
    nir_size = download_cdse_band(
        product_id,
        token,
        red_folder,
        nir_name,
        nir_path
    )

    app.logger.info(
        "Both Sentinel-2 bands downloaded successfully."
    )

    return {
        "red_path": red_path,
        "nir_path": nir_path,
        "red_filename": red_name,
        "nir_filename": nir_name,
        "red_size": red_size,
        "nir_size": nir_size,
        "product_id": product_id
    }


# #
# RASTER METADATA
# #

def extract_metadata(src):
    if not src.crs:
        raise ValueError(
            "This image has no CRS. Upload a georeferenced GeoTIFF."
        )

    bounds = src.bounds

    center_x = (bounds.left + bounds.right) / 2
    center_y = (bounds.bottom + bounds.top) / 2

    longitude, latitude = transform(
        src.crs,
        "EPSG:4326",
        [center_x],
        [center_y]
    )

    location = get_location(
        latitude[0],
        longitude[0]
    )

    tags = src.tags()

    return {
        "width": src.width,
        "height": src.height,
        "crs": str(src.crs),
        "bounds": {
            "left": bounds.left,
            "bottom": bounds.bottom,
            "right": bounds.right,
            "top": bounds.top
        },
        "resolution": list(src.res),
        "bands": src.count,
        "dtype": src.dtypes[0],
        "location": location,
        "mission": (
            tags.get("MISSION")
            or tags.get("SPACECRAFT_NAME")
            or "Uploaded satellite data"
        ),
        "product": (
            tags.get("PRODUCT_TYPE")
            or tags.get("PRODUCT")
            or "GeoTIFF"
        )
    }


# #
# NDVI, SAVI AND VEGETATION PROCESSING
# #

def process_satellite_image(
    red_path,
    nir_path,
    red_index=1,
    nir_index=1
):
    with rasterio.open(red_path) as red_src, \
         rasterio.open(nir_path) as nir_src:

        if red_src.shape != nir_src.shape:
            raise ValueError(
                "Red and NIR dimensions do not match."
            )

        if red_src.crs != nir_src.crs:
            raise ValueError(
                "Red and NIR CRS do not match."
            )

        if not red_src.transform.almost_equals(nir_src.transform):
            raise ValueError(
                "Red and NIR spatial transforms do not match."
            )

        if not 1 <= red_index <= red_src.count:
            raise ValueError("Invalid Red band index.")

        if not 1 <= nir_index <= nir_src.count:
            raise ValueError("Invalid NIR band index.")

        red_data = red_src.read(red_index, masked=True)
        nir_data = nir_src.read(nir_index, masked=True)

        red = red_data.astype(np.float32).filled(np.nan)
        nir = nir_data.astype(np.float32).filled(np.nan)

        red_mask = np.ma.getmaskarray(red_data)
        nir_mask = np.ma.getmaskarray(nir_data)

        profile = red_src.profile.copy()
        metadata = extract_metadata(red_src)

    valid = (
        np.isfinite(red)
        & np.isfinite(nir)
        & ~red_mask
        & ~nir_mask
        & (red != 65535)
        & (nir != 65535)
        & ((red + nir) > 0)
    )

    if not np.any(valid):
        raise ValueError("No valid satellite pixels found.")

    reflectance_scale = (
        10000.0
        if np.issubdtype(np.dtype(profile["dtype"]), np.integer)
        else 1.0
    )

    red_reflectance = red / reflectance_scale
    nir_reflectance = nir / reflectance_scale

    denominator = nir + red

    ndvi = np.full(
        red.shape,
        -9999.0,
        dtype=np.float32
    )

    ndvi[valid] = (
        (nir[valid] - red[valid])
        / denominator[valid]
    )

    savi_denominator = (
        nir_reflectance
        + red_reflectance
        + 0.5
    )

    savi = np.full(
        red.shape,
        -9999.0,
        dtype=np.float32
    )

    savi_valid = valid & (savi_denominator != 0)

    savi[savi_valid] = (
        (
            nir_reflectance[savi_valid]
            - red_reflectance[savi_valid]
        )
        * 1.5
        / savi_denominator[savi_valid]
    )

    # 1 = vegetation, 0 = non-vegetation, 255 = invalid

    vegetation = np.full(
        red.shape,
        255,
        dtype=np.uint8
    )

    vegetation[valid] = (
        ndvi[valid] >= 0.30
    ).astype(np.uint8)

    output_profile = profile.copy()

    output_profile.update(
        driver="GTiff",
        count=1,
        dtype="float32",
        nodata=-9999.0,
        compress="lzw"
    )

    with rasterio.open(NDVI_FILE, "w", **output_profile) as dst:
        dst.write(ndvi, 1)

    with rasterio.open(SAVI_FILE, "w", **output_profile) as dst:
        dst.write(savi, 1)

    mask_profile = profile.copy()

    mask_profile.update(
        driver="GTiff",
        count=1,
        dtype="uint8",
        nodata=255,
        compress="lzw"
    )

    with rasterio.open(
        VEGETATION_FILE,
        "w",
        **mask_profile
    ) as dst:
        dst.write(vegetation, 1)

    ndvi_display = np.ma.masked_where(~valid, ndvi)
    savi_display = np.ma.masked_where(~savi_valid, savi)
    vegetation_display = np.ma.masked_where(
        vegetation == 255,
        vegetation
    )

    plt.imsave(
        NDVI_PREVIEW,
        ndvi_display,
        cmap="RdYlGn",
        vmin=-1,
        vmax=1
    )

    plt.imsave(
        SAVI_PREVIEW,
        savi_display,
        cmap="RdYlGn",
        vmin=-1,
        vmax=1
    )

    plt.imsave(
        VEGETATION_PREVIEW,
        vegetation_display,
        cmap="gray",
        vmin=0,
        vmax=1
    )

    return {
        "metadata": metadata,
        "valid_pixels": int(np.count_nonzero(valid)),
        "invalid_pixels": int(valid.size - np.count_nonzero(valid)),
        "reflectance_scale_assumption": reflectance_scale
    }


# #
# RASTER STATISTICS
# #


def get_raster_statistics(path):
    if not path.exists():
        return None

    count = 0
    mean = 0.0
    m2 = 0.0
    minimum = float("inf")
    maximum = float("-inf")

    try:
        with rasterio.open(path) as src:

            # Process small raster blocks instead of loading
            # the complete satellite image into RAM.
            for _, window in src.block_windows(1):

                block = src.read(
                    1,
                    window=window,
                    masked=True
                )

                values = block.compressed()
                values = values[np.isfinite(values)]

                if values.size == 0:
                    continue

                block_count = int(values.size)
                block_mean = float(np.mean(values))
                block_m2 = float(
                    np.sum((values - block_mean) ** 2)
                )

                block_min = float(np.min(values))
                block_max = float(np.max(values))

                if count == 0:
                    count = block_count
                    mean = block_mean
                    m2 = block_m2
                    minimum = block_min
                    maximum = block_max
                    continue

                combined_count = count + block_count
                delta = block_mean - mean

                m2 += (
                    block_m2
                    + delta * delta
                    * count * block_count
                    / combined_count
                )

                mean += delta * block_count / combined_count

                count = combined_count

                minimum = min(minimum, block_min)
                maximum = max(maximum, block_max)

        if count == 0:
            return None

        std = np.sqrt(max(m2 / count, 0.0))

        return {
            "mean": round(float(mean), 4),
            "min": round(float(minimum), 4),
            "max": round(float(maximum), 4),
            "std": round(float(std), 4),
            "valid_pixels": int(count)
        }

    except Exception:
        app.logger.exception(
            "Raster statistics calculation failed: %s",
            path
        )
        raise


# #
# VEGETATION STATISTICS

def get_vegetation_statistics(path):
    if not path.exists():
        return None

    vegetation_pixels = 0
    non_vegetation_pixels = 0

    try:
        with rasterio.open(path) as src:

            # Count pixels block by block to reduce RAM usage.
            for _, window in src.block_windows(1):

                block = src.read(
                    1,
                    window=window,
                    masked=True
                )

                values = block.compressed()

                vegetation_pixels += int(
                    np.count_nonzero(values == 1)
                )

                non_vegetation_pixels += int(
                    np.count_nonzero(values == 0)
                )

        valid_pixels = (
            vegetation_pixels + non_vegetation_pixels
        )

        if valid_pixels == 0:
            return None

        return {
            "vegetation_pixels": vegetation_pixels,
            "non_vegetation_pixels": non_vegetation_pixels,
            "valid_pixels": valid_pixels,
            "coverage": round(
                vegetation_pixels / valid_pixels * 100,
                2
            )
        }

    except Exception:
        app.logger.exception(
            "Vegetation statistics calculation failed: %s",
            path
        )
        raise

# #
# SAVE HISTORY
# #

def save_history_record(result, source, scene_id=None):
    try:
        location = result["metadata"]["location"]

        outputs = {
            "ndvi": str(NDVI_FILE),
            "savi": str(SAVI_FILE),
            "vegetation": str(VEGETATION_FILE),
            "ndvi_preview": str(NDVI_PREVIEW),
            "savi_preview": str(SAVI_PREVIEW),
            "vegetation_preview": str(VEGETATION_PREVIEW)
        }

        with sqlite3.connect(DB_FILE) as conn:
            conn.execute("""
                INSERT INTO analysis_history (
                    created_at, source, scene_id, location,
                    metadata, processing, ndvi, savi,
                    vegetation, outputs
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                datetime.now().isoformat(timespec="seconds"),
                source,
                scene_id,
                location.get("name"),
                json.dumps(result["metadata"]),
                json.dumps(result.get("processing", {})),
                json.dumps(get_raster_statistics(NDVI_FILE)),
                json.dumps(get_raster_statistics(SAVI_FILE)),
                json.dumps(get_vegetation_statistics(VEGETATION_FILE)),
                json.dumps(outputs)
            ))

    except Exception:
        app.logger.exception("Unable to save analysis history.")


# #
# SAVE LATEST ANALYSIS
# #

def save_latest_analysis(result):
    global LATEST_ANALYSIS

    LATEST_ANALYSIS = {
        "ndvi_file": NDVI_FILE,
        "savi_file": SAVI_FILE,
        "vegetation_file": VEGETATION_FILE,
        "location": result["metadata"]["location"],
        "metadata": result["metadata"],
        "processing": {
            "valid_pixels": result["valid_pixels"],
            "invalid_pixels": result["invalid_pixels"],
            "reflectance_scale_assumption":
                result["reflectance_scale_assumption"]
        }
    }


# #
# COMMON PROCESSING RESPONSE
# #

def create_processing_response(result, source):
    return {
        "success": True,
        "message": "Satellite image processed successfully.",
        "source": source,
        "metadata": result["metadata"],
        "processing": {
            "valid_pixels": result["valid_pixels"],
            "invalid_pixels": result["invalid_pixels"],
            "reflectance_scale_assumption":
                result["reflectance_scale_assumption"]
        },
        "outputs": {
            "ndvi": "/outputs/uploaded_ndvi_map.tiff",
            "savi": "/outputs/uploaded_savi_map.tiff",
            "vegetation": "/outputs/uploaded_vegetation_mask.tiff",
            "ndvi_preview": "/outputs/uploaded_ndvi_preview.png",
            "savi_preview": "/outputs/uploaded_savi_preview.png",
            "vegetation_preview":
                "/outputs/uploaded_vegetation_preview.png"
        }
    }


# #
# HOME PAGE
# #

@app.route("/")
def home():
    return render_template("index.html")


# #
# SENTINEL-2 SEARCH API
# #

@app.route("/api/satellite-search", methods=["POST"])
def satellite_search():
    try:
        data = request.get_json(silent=True) or {}

        location = str(data.get("location", "")).strip()
        start_date = str(data.get("start_date", "")).strip()
        end_date = str(data.get("end_date", "")).strip()

        cloud_cover = float(data.get("cloud_cover", 20))

        if not location:
            raise ValueError("Please enter a location.")

        start = datetime.strptime(start_date, "%Y-%m-%d").date()
        end = datetime.strptime(end_date, "%Y-%m-%d").date()

        if start > end:
            raise ValueError("Start date cannot be after end date.")

        if end > datetime.now(timezone.utc).date():
            raise ValueError("End date cannot be in the future.")

        if not 0 <= cloud_cover <= 100:
            raise ValueError("Cloud cover must be between 0 and 100.")

        result = search_sentinel2(
            location,
            start_date,
            end_date,
            cloud_cover
        )

        return jsonify({
            "success": True,
            "satellite": "Sentinel-2",
            "collection": "sentinel-2-l2a",
            **result
        })

    except ValueError as error:
        return jsonify({
            "success": False,
            "error": str(error)
        }), 400

    except requests.RequestException:
        app.logger.exception("Copernicus catalogue request failed.")

        return jsonify({
            "success": False,
            "error": (
                "Copernicus catalogue is unavailable. Please try again."
            )
        }), 502

    except Exception:
        app.logger.exception("Satellite search error.")

        return jsonify({
            "success": False,
            "error": "Satellite search failed."
        }), 500


# #
# DOWNLOAD SELECTED SCENE AND PROCESS BANDS
# #

@app.route("/api/satellite-download", methods=["POST"])
def satellite_download():
    try:
        data = request.get_json(silent=True) or {}

        scene_id = str(data.get("scene_id", "")).strip()

        app.logger.info(
            "Satellite download requested: %s",
            scene_id
        )

        if not scene_id:
            raise ValueError("Please select a satellite scene.")

        if not re.fullmatch(
            r"S2[ABC]_MSIL2A_[A-Za-z0-9_]+",
            scene_id
        ):
            raise ValueError(
                f"Invalid Sentinel-2 scene identifier: {scene_id}"
            )

        app.logger.info("Starting Copernicus band download.")

        downloaded = download_sentinel2_bands(scene_id)

        result = process_satellite_image(
            downloaded["red_path"],
            downloaded["nir_path"]
        )

        save_latest_analysis(result)
        save_history_record(result, "copernicus_download", scene_id)

        response_data = create_processing_response(
            result,
            "copernicus_download"
        )

        response_data["scene_id"] = scene_id

        response_data["download"] = {
            "scene_id": scene_id,
            "product_id": downloaded["product_id"],
            "red_band": downloaded["red_filename"],
            "nir_band": downloaded["nir_filename"],
            "red_size_bytes": downloaded["red_size"],
            "nir_size_bytes": downloaded["nir_size"]
        }

        response_data["message"] = (
            "Sentinel-2 bands downloaded and processed successfully."
        )

        app.logger.info(
            "Satellite scene processing completed: %s",
            scene_id
        )

        return jsonify(response_data), 200

    except ValueError as error:
        app.logger.exception(
            "Satellite download validation or configuration error."
        )

        return jsonify({
            "success": False,
            "error": str(error)
        }), 400

    except requests.RequestException as error:
        app.logger.exception(
            "Copernicus API or band download request failed."
        )

        return jsonify({
            "success": False,
            "error": f"Copernicus request failed: {str(error)}"
        }), 502

    except Exception as error:
        app.logger.exception(
            "Unexpected Sentinel-2 download processing error."
        )

        return jsonify({
            "success": False,
            "error": str(error)
        }), 500


# #
# MANUAL TIFF / JP2 UPLOAD
# #

@app.route("/upload", methods=["POST"])
def upload_satellite():
    files = [
        file
        for file in request.files.getlist("files")
        if file and file.filename
    ]

    if not files:
        return jsonify({
            "success": False,
            "error": "Please select satellite TIFF files."
        }), 400

    if len(files) > 2:
        return jsonify({
            "success": False,
            "error": (
                "Upload one multiband TIFF or two separate band TIFFs."
            )
        }), 400

    saved_paths = []

    try:
        for file in files:
            if not allowed_file(file.filename):
                raise ValueError(
                    "Only TIFF and JP2 files are supported."
                )

            safe_name = secure_filename(file.filename)

            if not safe_name:
                raise ValueError("Invalid filename.")

            destination = UPLOAD_DIR / (
                f"{uuid.uuid4().hex}_{safe_name}"
            )

            file.save(destination)
            saved_paths.append(destination)

        red_index = int(request.form.get("red_band_index", 1))
        nir_index = int(request.form.get("nir_band_index", 1))

        if len(saved_paths) == 2:
            red_file, nir_file = identify_separate_bands(files)

            red_position = files.index(red_file)
            nir_position = files.index(nir_file)

            red_path = saved_paths[red_position]
            nir_path = saved_paths[nir_position]

            red_index = 1
            nir_index = 1

        else:
            red_path = saved_paths[0]
            nir_path = saved_paths[0]

        with rasterio.open(red_path) as src:
            if len(saved_paths) == 1 and (
                src.count < max(red_index, nir_index)
            ):
                raise ValueError(
                    "Selected band indexes are unavailable in this TIFF."
                )

        result = process_satellite_image(
            red_path,
            nir_path,
            red_index,
            nir_index
        )

        save_latest_analysis(result)
        save_history_record(result, "uploaded")

        return jsonify(
            create_processing_response(result, "uploaded")
        )

    except Exception as error:
        app.logger.exception("Satellite processing error.")

        for path in saved_paths:
            path.unlink(missing_ok=True)

        return jsonify({
            "success": False,
            "error": str(error)
        }), 400


# #
# RESEARCH STATISTICS API
# #

@app.route("/api/research-stats")
def research_stats():
    if LATEST_ANALYSIS:
        ndvi_file = LATEST_ANALYSIS["ndvi_file"]
        savi_file = LATEST_ANALYSIS["savi_file"]
        vegetation_file = LATEST_ANALYSIS["vegetation_file"]

        location = LATEST_ANALYSIS["location"]
        metadata = LATEST_ANALYSIS["metadata"]
        processing = LATEST_ANALYSIS["processing"]

        source = "uploaded"

    else:
        ndvi_file = OUTPUT_DIR / "ndvi_map.tiff"
        savi_file = OUTPUT_DIR / "savi_map.tiff"
        vegetation_file = OUTPUT_DIR / "vegetation_mask.tiff"

        location = {"name": "Wuhan, China"}

        metadata = {
            "location": location,
            "crs": "EPSG:32650",
            "mission": "Sentinel-2",
            "product": "Level-2A"
        }

        processing = None
        source = "sample"

    try:
        return jsonify({
            "success": True,
            "source": source,
            "location": location,
            "metadata": metadata,
            "processing": processing,
            "ndvi": get_raster_statistics(ndvi_file),
            "savi": get_raster_statistics(savi_file),
            "vegetation": get_vegetation_statistics(vegetation_file)
        })

    except Exception:
        app.logger.exception("Research statistics error.")

        return jsonify({
            "success": False,
            "error": "Unable to read research statistics."
        }), 500


# #
# ANALYSIS HISTORY API
# #

@app.route("/api/history", methods=["GET"])
def get_analysis_history():
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row

        rows = conn.execute("""
            SELECT * FROM analysis_history
            ORDER BY id DESC
        """).fetchall()

    history = []

    for row in rows:
        item = dict(row)

        for key in [
            "metadata",
            "processing",
            "ndvi",
            "savi",
            "vegetation",
            "outputs"
        ]:
            item[key] = json.loads(item[key]) if item[key] else None

        history.append(item)

    return jsonify({
        "success": True,
        "history": history
    })


@app.route("/api/history/<int:history_id>", methods=["DELETE"])
def delete_analysis_history(history_id):
    with sqlite3.connect(DB_FILE) as conn:
        cursor = conn.execute(
            "DELETE FROM analysis_history WHERE id = ?",
            (history_id,)
        )

    if cursor.rowcount == 0:
        return jsonify({
            "success": False,
            "error": "History record not found."
        }), 404

    return jsonify({
        "success": True,
        "message": "History record deleted."
    })


# #
# AI CLASSIFICATION, SPECTRAL INDEX AND EXPORT APIs
# #

def extract_eurosat_features_from_array(rgb):
    """Build the same 162-feature vector used by machine_learning.py."""

    image = Image.fromarray(rgb.astype(np.uint8), mode="RGB")
    image = image.resize((64, 64))

    img = np.asarray(image, dtype=np.float32) / 255.0
    features = []

    for channel in range(3):
        histogram, _ = np.histogram(
            img[:, :, channel],
            bins=32,
            range=(0, 1),
            density=True
        )

        features.extend(histogram)

    for channel in range(3):
        channel_data = img[:, :, channel]

        features.extend([
            np.mean(channel_data),
            np.std(channel_data),
            np.min(channel_data),
            np.max(channel_data),
            np.median(channel_data)
        ])

    gray = (
        0.299 * img[:, :, 0]
        + 0.587 * img[:, :, 1]
        + 0.114 * img[:, :, 2]
    )

    gray_hist, _ = np.histogram(
        gray,
        bins=32,
        range=(0, 1),
        density=True
    )

    features.extend(gray_hist)

    gradient_y, gradient_x = np.gradient(gray)

    magnitude = np.sqrt(gradient_x ** 2 + gradient_y ** 2)
    orientation = np.arctan2(gradient_y, gradient_x)

    orientation_hist, _ = np.histogram(
        orientation,
        bins=16,
        range=(-np.pi, np.pi),
        weights=magnitude
    )

    orientation_hist = orientation_hist / (
        orientation_hist.sum() + 1e-8
    )

    features.extend(orientation_hist)

    features.extend([
        np.mean(magnitude),
        np.std(magnitude),
        np.max(magnitude)
    ])

    vector = np.asarray(features, dtype=np.float32)

    if vector.size != 162:
        raise ValueError(
            f"Expected 162 model features, generated {vector.size}."
        )

    return vector.reshape(1, -1)


# #
# AI CLASSIFICATION API
# #

@app.route("/api/classify", methods=["POST"])
def classify_satellite_scene():
    uploaded = request.files.get("image")

    if not uploaded or not uploaded.filename:
        return jsonify({
            "success": False,
            "error": "Choose an RGB GeoTIFF first."
        }), 400

    if Path(uploaded.filename).suffix.lower() not in {".tif", ".tiff"}:
        return jsonify({
            "success": False,
            "error": "Upload an RGB GeoTIFF (.tif or .tiff)."
        }), 400

    if not MODEL_FILE.exists():
        return jsonify({
            "success": False,
            "error": (
                "Trained model not found. Train it first using "
                "src/machine_learning.py."
            )
        }), 400

    saved_path = CLASSIFICATION_UPLOAD_DIR / (
        f"{uuid.uuid4().hex}_{secure_filename(uploaded.filename)}"
    )

    uploaded.save(saved_path)

    try:
        with rasterio.open(saved_path) as src:
            if src.count < 3:
                raise ValueError(
                    "RGB classification requires at least 3 bands "
                    "(Red, Green, Blue)."
                )

            rgb = np.stack([
                src.read(1),
                src.read(2),
                src.read(3)
            ], axis=-1)

            if np.issubdtype(rgb.dtype, np.integer):
                rgb = np.clip(
                    rgb.astype(np.float32) / 10000.0 * 255.0,
                    0,
                    255
                )
            else:
                finite = rgb[np.isfinite(rgb)]

                if finite.size and finite.max() <= 1.5:
                    rgb = rgb * 255.0
                else:
                    low, high = np.nanpercentile(rgb, [2, 98])
                    rgb = (
                        (rgb - low)
                        / max(high - low, 1e-8)
                        * 255.0
                    )

            rgb = np.nan_to_num(
                rgb,
                nan=0.0,
                posinf=255.0,
                neginf=0.0
            )

            rgb = np.clip(rgb, 0, 255).astype(np.uint8)

        package = joblib.load(MODEL_FILE)

        model = (
            package.get("model")
            if isinstance(package, dict)
            else package
        )

        if model is None:
            raise ValueError(
                "The saved model package does not contain a model."
            )

        features = extract_eurosat_features_from_array(rgb)

        predicted = str(model.predict(features)[0])

        probabilities = {}

        if hasattr(model, "predict_proba"):
            probabilities = {
                str(name): round(float(probability) * 100, 2)
                for name, probability in zip(
                    model.classes_,
                    model.predict_proba(features)[0]
                )
            }

        confidence = probabilities.get(predicted)

        return jsonify({
            "success": True,
            "classification_type": "scene_level_rgb",
            "predicted_class": predicted,
            "confidence": confidence,
            "probabilities": probabilities,
            "model": "Random Forest",
            "dataset": "EuroSAT RGB",
            "model_test_accuracy": 84.09,
            "feature_count": int(features.shape[1]),
            "message": (
                "Scene-level prediction from an RGB image. "
                "Model test accuracy is a separate EuroSAT benchmark, "
                "not this scene's verified accuracy."
            )
        })

    except Exception as error:
        app.logger.exception("AI classification failed.")

        return jsonify({
            "success": False,
            "error": str(error)
        }), 400

    finally:
        saved_path.unlink(missing_ok=True)


# #
# SPECTRAL INDEX API
# #

@app.route("/api/spectral-index/<index_name>")
def spectral_index(index_name):
    index_name = index_name.lower()

    index_files = {
        "ndvi": (
            NDVI_FILE,
            NDVI_PREVIEW,
            "Normalized Difference Vegetation Index"
        ),
        "savi": (
            SAVI_FILE,
            SAVI_PREVIEW,
            "Soil Adjusted Vegetation Index"
        )
    }

    if index_name not in index_files:
        return jsonify({
            "success": False,
            "error": (
                "Available indices for the current B04/B08 workflow "
                "are NDVI and SAVI. Other indices require additional "
                "spectral bands."
            )
        }), 400

    raster_path, preview_path, label = index_files[index_name]

    if not raster_path.exists():
        return jsonify({
            "success": False,
            "error": (
                "Run satellite analysis first; "
                "the selected index is not available yet."
            )
        }), 404

    return jsonify({
        "success": True,
        "index": index_name.upper(),
        "label": label,
        "statistics": get_raster_statistics(raster_path),
        "preview": f"/outputs/{preview_path.name}"
    })


# #
# CSV EXPORT
# #

@app.route("/api/export/csv")
def export_research_csv():
    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow(["Metric", "Value"])

    writer.writerow([
        "Generated At",
        datetime.now().isoformat(timespec="seconds")
    ])

    writer.writerow([
        "Study Area",
        (LATEST_ANALYSIS or {}).get(
            "location", {}
        ).get("name", "Not available")
    ])

    for label, path in [
        ("NDVI", NDVI_FILE),
        ("SAVI", SAVI_FILE)
    ]:
        stats = get_raster_statistics(path) or {}

        for key in [
            "mean",
            "min",
            "max",
            "std",
            "valid_pixels"
        ]:
            writer.writerow([
                f"{label} {key}",
                stats.get(key, "")
            ])

    vegetation = get_vegetation_statistics(
        VEGETATION_FILE
    ) or {}

    for key, value in vegetation.items():
        writer.writerow([
            f"Vegetation {key}",
            value
        ])

    response = app.response_class(
        output.getvalue(),
        mimetype="text/csv"
    )

    response.headers["Content-Disposition"] = (
        "attachment; filename=earthinsight_research_report.csv"
    )

    return response


# #
# PDF EXPORT
# #

@app.route("/api/report/pdf")
def export_research_pdf():
    pdf_path = OUTPUT_DIR / "earthinsight_research_report.pdf"

    ndvi_stats = get_raster_statistics(NDVI_FILE) or {}
    savi_stats = get_raster_statistics(SAVI_FILE) or {}

    vegetation_stats = get_vegetation_statistics(
        VEGETATION_FILE
    ) or {}

    metadata = (LATEST_ANALYSIS or {}).get("metadata", {})

    location = metadata.get(
        "location", {}
    ).get("name", "Not available")

    try:
        with PdfPages(pdf_path) as pdf:
            fig = plt.figure(figsize=(8.27, 11.69))

            fig.suptitle(
                "EarthInsight - Satellite Research Report",
                fontsize=18,
                fontweight="bold",
                y=0.96
            )

            lines = [
                f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                f"Study area: {location}",
                f"Satellite: {metadata.get('mission', 'Sentinel-2 / uploaded data')}",
                f"CRS: {metadata.get('crs', 'Not available')}",
                "",
                "SPECTRAL INDEX STATISTICS"
            ]

            for label, stats in [
                ("NDVI", ndvi_stats),
                ("SAVI", savi_stats)
            ]:
                lines.append(label)

                for key in [
                    "mean",
                    "min",
                    "max",
                    "std",
                    "valid_pixels"
                ]:
                    lines.append(
                        f"  {key.replace('_', ' ').title()}: "
                        f"{stats.get(key, 'Not available')}"
                    )

            lines += ["", "VEGETATION STATISTICS"]

            for key, value in vegetation_stats.items():
                lines.append(
                    f"  {key.replace('_', ' ').title()}: {value}"
                )

            lines += [
                "",
                "Method note: NDVI and SAVI were calculated from "
                "the available Red (B04) and NIR (B08) bands.",
                "This report does not infer unavailable spectral "
                "indices or per-scene AI accuracy."
            ]

            fig.text(
                0.10,
                0.88,
                "\n".join(lines),
                va="top",
                fontsize=10,
                linespacing=1.6
            )

            plt.axis("off")
            pdf.savefig(fig, bbox_inches="tight")
            plt.close(fig)

        return send_from_directory(
            OUTPUT_DIR,
            pdf_path.name,
            as_attachment=True
        )

    except Exception as error:
        app.logger.exception("PDF report generation failed.")

        return jsonify({
            "success": False,
            "error": str(error)
        }), 500


# #
# SERVE OUTPUT FILES
# #

@app.route("/outputs/<path:filename>")
def view_output(filename):
    return send_from_directory(
        OUTPUT_DIR,
        filename
    )


# #
# APPLICATION HEALTH
# #

@app.route("/health")
def health():
    return jsonify({
        "application": "EarthInsight",
        "status": "running"
    })


# #
# FILE SIZE ERROR
# #

@app.errorhandler(413)
def file_too_large(error):
    return jsonify({
        "success": False,
        "error": (
            "File too large. Maximum upload size is 500 MB."
        )
    }), 413

# RUN APPLICATION

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )
