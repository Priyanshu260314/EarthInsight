<img width="1853" height="657" alt="Screenshot 2026-11-29 142855" src="https://github.com/user-attachments/assets/78d2228f-cf1a-4102-8918-2486c6d7e265" /># EarthInsight
### Satellite Image Analysis & Vegetation Monitoring System

EarthInsight is a remote sensing research project developed to analyze Sentinel-2 satellite imagery, calculate vegetation indices, detect vegetation, and perform land-cover classification using machine learning.

## Features

- **Satellite Image Upload:** Upload GeoTIFF images, including separate Red (B04) and NIR (B08) bands.
- **Satellite Search:** Search and download Sentinel-2 satellite scenes.
- **NDVI Analysis:** Calculate and visualize Normalized Difference Vegetation Index.
- **SAVI Analysis:** Calculate and visualize Soil Adjusted Vegetation Index.
- **Vegetation Detection:** Generate vegetation masks using NDVI thresholding.
- **AI Classification:** Perform land-cover classification using a Random Forest model.
- **Geospatial Metadata:** Extract image metadata and geographic location.
- **Analysis History:** View and delete previous analysis records.
- **Research Statistics:** Display vegetation coverage, mean NDVI, mean SAVI, and pixel statistics.

## Technologies Used

- Python
- Flask
- HTML
- CSS
- JavaScript
- Rasterio
- NumPy
- Matplotlib
- Scikit-learn

## AI Model Information

| Parameter | Value |
|---|---|
| Model | Random Forest |
| Dataset | EuroSAT |
| Test Accuracy | 84.09% |
| Feature Count | 162 |
| Dataset Images | 27,000 |
| Land-cover Classes | 10 |

## Vegetation Indices

**NDVI (Normalized Difference Vegetation Index)**

\[
NDVI = \frac{NIR-Red}{NIR+Red}
\]

**SAVI (Soil Adjusted Vegetation Index)**

\[
SAVI = \frac{(NIR-Red)(1+L)}{NIR+Red+L}
\]

## Project Screenshots

### Dashboard
<img width="1920" height="880" alt="Screenshot 2026-11-29 142556" src="https://github.com/user-attachments/assets/76ac2c8b-b1d9-4cb4-ad81-3cfb851bd01e" />

### NDVI Analysis
<img width="1854" height="739" alt="Screenshot 2026-11-29 142855" src="https://github.com/user-attachments/assets/4c390c5c-cc9c-485f-8890-1881df6da38b" />

### AI Classification
<img width="1887" height="884" alt="Screenshot 2026-11-29 151241" src="https://github.com/user-attachments/assets/faa7231f-a44b-458e-9d5f-c18667b1e207" />

### Satellite Search
<img width="1920" height="878" alt="Screenshot 2026-11-29 142657" src="https://github.com/user-attachments/assets/bfc60397-7ba4-4a54-b097-4a4d3a84a2ec" />

### Analysis History
<img width="1920" height="888" alt="Screenshot 2026-11-29 154355" src="https://github.com/user-attachments/assets/a1b896f6-0be5-4da6-9cf6-55589cb99107" />

### Research Analytics
<img width="1853" height="657" alt="Screenshot 2026-11-29 142855" src="https://github.com/user-attachments/assets/f6037dd7-1b0f-41fd-ac5f-747f4d0c5651" />

## Installation and Setup

**1. Clone the repository**

```bash
git clone https://github.com/Priyanshu260314/EarthInsight.git
```

**2. Open the project directory**

```bash
cd EarthInsight
```

**3. Install dependencies**

```bash
pip install -r requirements.txt
```

**4. Run the application**

```bash
python app.py
```

**5. Open in browser**

```text
http://127.0.0.1:5000
```

## Author

**Priyanshu**

GitHub: [Priyanshu260314](https://github.com/Priyanshu260314)
