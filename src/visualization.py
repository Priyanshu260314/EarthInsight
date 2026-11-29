
import numpy as np
import rasterio
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.ticker import FuncFormatter

from config import (
    NDVI_OUTPUT,
    SAVI_OUTPUT,
    VEGETATION_OUTPUT,
    NDVI_PREVIEW,
    VEGETATION_PREVIEW,
    OUTPUT_DIR
)


def read_raster(path):
    """Read raster and preserve its NoData mask."""

    with rasterio.open(path) as src:
        data = src.read(1, masked=True)
        transform = src.transform
        crs = src.crs
        bounds = src.bounds

    return data, transform, crs, bounds


def coordinate_formatter(value, axis):
    """Format projected coordinates in kilometres."""

    return f"{value / 1000:.1f}"


def create_ndvi_map():
    """Create a professional NDVI visualization."""

    ndvi_data, transform, crs, bounds = read_raster(
        NDVI_OUTPUT
    )

    ndvi = np.ma.masked_invalid(
        np.ma.filled(ndvi_data, np.nan)
    )

    fig, ax = plt.subplots(figsize=(12, 9))

    image = ax.imshow(
        ndvi,
        cmap="RdYlGn",
        vmin=-1,
        vmax=1,
        extent=[
            bounds.left,
            bounds.right,
            bounds.bottom,
            bounds.top
        ],
        origin="upper"
    )

    colorbar = fig.colorbar(
        image,
        ax=ax,
        shrink=0.75,
        pad=0.03
    )

    colorbar.set_label(
        "Normalized Difference Vegetation Index (NDVI)",
        fontsize=11
    )

    ax.set_title(
        "EARTHINSIGHT | VEGETATION SPECTRAL ANALYSIS",
        fontsize=15,
        fontweight="bold",
        pad=18
    )

    ax.set_xlabel("Easting (km)")
    ax.set_ylabel("Northing (km)")

    ax.xaxis.set_major_formatter(
        FuncFormatter(coordinate_formatter)
    )

    ax.yaxis.set_major_formatter(
        FuncFormatter(coordinate_formatter)
    )

    ax.text(
        0.02,
        0.02,
        f"Study Area: Wuhan, China\nCRS: {crs}\nResolution: {abs(transform.a):.2f} x {abs(transform.e):.2f} map units",
        transform=ax.transAxes,
        fontsize=9,
        verticalalignment="bottom",
        bbox=dict(
            boxstyle="round,pad=0.5",
            facecolor="white",
            alpha=0.85
        )
    )

    ax.grid(
        linestyle="--",
        linewidth=0.4,
        alpha=0.3
    )

    plt.tight_layout()

    fig.savefig(
        NDVI_PREVIEW,
        dpi=300,
        bbox_inches="tight"
    )

    plt.close(fig)

    print("NDVI map saved:", NDVI_PREVIEW)


def create_vegetation_map():
    """Create a vegetation classification map."""

    vegetation_data, transform, crs, bounds = read_raster(
        VEGETATION_OUTPUT
    )

    vegetation = vegetation_data.filled(255)

    # 0 = Non-vegetation
    # 1 = Vegetation
    # 255 = NoData

    colors = [
        "#d95f02",
        "#238b45",
        "#bdbdbd"
    ]

    cmap = ListedColormap(colors)

    norm = BoundaryNorm(
        [-0.5, 0.5, 1.5, 255.5],
        cmap.N
    )

    fig, ax = plt.subplots(figsize=(12, 9))

    image = ax.imshow(
        vegetation,
        cmap=cmap,
        norm=norm,
        extent=[
            bounds.left,
            bounds.right,
            bounds.bottom,
            bounds.top
        ],
        origin="upper"
    )

    from matplotlib.patches import Patch

    legend_items = [
        Patch(facecolor=colors[0], label="Non-vegetation"),
        Patch(facecolor=colors[1], label="Vegetation"),
        Patch(facecolor=colors[2], label="NoData")
    ]

    ax.legend(
        handles=legend_items,
        loc="upper right",
        framealpha=0.9
    )

    ax.set_title(
        "EARTHINSIGHT | VEGETATION DETECTION MAP",
        fontsize=15,
        fontweight="bold",
        pad=18
    )

    ax.set_xlabel("Easting (km)")
    ax.set_ylabel("Northing (km)")

    ax.xaxis.set_major_formatter(
        FuncFormatter(coordinate_formatter)
    )

    ax.yaxis.set_major_formatter(
        FuncFormatter(coordinate_formatter)
    )

    ax.text(
        0.02,
        0.02,
        f"Study Area: Wuhan, China\nCRS: {crs}\nClassification: NDVI threshold",
        transform=ax.transAxes,
        fontsize=9,
        verticalalignment="bottom",
        bbox=dict(
            boxstyle="round,pad=0.5",
            facecolor="white",
            alpha=0.85
        )
    )

    ax.grid(
        linestyle="--",
        linewidth=0.4,
        alpha=0.3
    )

    plt.tight_layout()

    fig.savefig(
        VEGETATION_PREVIEW,
        dpi=300,
        bbox_inches="tight"
    )

    plt.close(fig)

    print("Vegetation map saved:", VEGETATION_PREVIEW)


def generate_research_statistics():
    """Calculate statistical properties of NDVI and SAVI."""

    print("\nGENERATING RESEARCH STATISTICS")
    print("=" * 45)

    ndvi_data, _, _, _ = read_raster(NDVI_OUTPUT)
    savi_data, _, _, _ = read_raster(SAVI_OUTPUT)

    ndvi = ndvi_data.compressed()
    savi = savi_data.compressed()

    ndvi = ndvi[np.isfinite(ndvi)]
    savi = savi[np.isfinite(savi)]

    if len(ndvi) == 0 or len(savi) == 0:
        raise ValueError(
            "No valid NDVI or SAVI pixels found."
        )

    print("\nNDVI STATISTICS")
    print("-" * 30)
    print(f"Valid Pixels: {len(ndvi)}")
    print(f"Minimum: {np.min(ndvi):.4f}")
    print(f"Maximum: {np.max(ndvi):.4f}")
    print(f"Mean: {np.mean(ndvi):.4f}")
    print(f"Standard Deviation: {np.std(ndvi):.4f}")

    print("\nSAVI STATISTICS")
    print("-" * 30)
    print(f"Valid Pixels: {len(savi)}")
    print(f"Minimum: {np.min(savi):.4f}")
    print(f"Maximum: {np.max(savi):.4f}")
    print(f"Mean: {np.mean(savi):.4f}")
    print(f"Standard Deviation: {np.std(savi):.4f}")


def create_research_histogram():
    """Generate NDVI and SAVI distribution histograms."""

    print("\nGENERATING RESEARCH HISTOGRAM")

    ndvi_data, _, _, _ = read_raster(NDVI_OUTPUT)
    savi_data, _, _, _ = read_raster(SAVI_OUTPUT)

    ndvi = ndvi_data.compressed()
    savi = savi_data.compressed()

    ndvi = ndvi[np.isfinite(ndvi)]
    savi = savi[np.isfinite(savi)]

    if len(ndvi) == 0 or len(savi) == 0:
        raise ValueError(
            "No valid pixels available for histogram."
        )

    fig, axes = plt.subplots(
        1,
        2,
        figsize=(14, 5)
    )

    axes[0].hist(
        ndvi,
        bins=60,
        range=(-1, 1),
        edgecolor="black",
        alpha=0.8
    )

    axes[0].axvline(
        np.mean(ndvi),
        linestyle="--",
        linewidth=2,
        label=f"Mean: {np.mean(ndvi):.3f}"
    )

    axes[0].set_title("NDVI Distribution")
    axes[0].set_xlabel("NDVI Value")
    axes[0].set_ylabel("Pixel Frequency")
    axes[0].legend()
    axes[0].grid(alpha=0.25)

    axes[1].hist(
        savi,
        bins=60,
        edgecolor="black",
        alpha=0.8
    )

    axes[1].axvline(
        np.mean(savi),
        linestyle="--",
        linewidth=2,
        label=f"Mean: {np.mean(savi):.3f}"
    )

    axes[1].set_title("SAVI Distribution")
    axes[1].set_xlabel("SAVI Value")
    axes[1].set_ylabel("Pixel Frequency")
    axes[1].legend()
    axes[1].grid(alpha=0.25)

    fig.suptitle(
        "EARTHINSIGHT | SPECTRAL INDEX DISTRIBUTION",
        fontsize=15,
        fontweight="bold"
    )

    plt.tight_layout()

    output_path = OUTPUT_DIR / "research_histogram.png"

    fig.savefig(
        output_path,
        dpi=300,
        bbox_inches="tight"
    )

    plt.close(fig)

    print("Research histogram saved:", output_path)


def generate_visualizations():

    print("\nGENERATING EARTHINSIGHT MAPS")
    print("=" * 45)

    create_ndvi_map()
    create_vegetation_map()
    generate_research_statistics()
    create_research_histogram()

    print("\nAll visualizations generated successfully.")


if __name__ == "__main__":

    try:
        generate_visualizations()

    except Exception as error:
        print("\nVISUALIZATION ERROR:")
        print(error)
