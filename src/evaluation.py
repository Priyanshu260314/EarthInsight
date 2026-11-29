
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import joblib

from pathlib import Path

from config import OUTPUT_DIR, RANDOM_FOREST_MODEL

# --------------------------------------------------
# 1. CONFIGURATION
# --------------------------------------------------

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

CONFUSION_FILE = OUTPUT_DIR / "confusion_matrix.csv"
REPORT_FILE = OUTPUT_DIR / "classification_report.csv"
METRICS_FILE = OUTPUT_DIR / "model_metrics.csv"

CONFUSION_PLOT = OUTPUT_DIR / "evaluation_confusion_matrix.png"
CLASS_PLOT = OUTPUT_DIR / "class_performance.png"
FEATURE_PLOT = OUTPUT_DIR / "feature_importance.png"
METRICS_PLOT = OUTPUT_DIR / "overall_performance.png"


# --------------------------------------------------
# 2. LOAD PREVIOUS RESULTS
# --------------------------------------------------

def load_evaluation_data():

    required_files = [
        CONFUSION_FILE,
        REPORT_FILE,
        METRICS_FILE,
        RANDOM_FOREST_MODEL
    ]

    for file_path in required_files:

        if not file_path.exists():
            raise FileNotFoundError(
                f"Required file missing: {file_path}"
            )

    confusion = pd.read_csv(
        CONFUSION_FILE,
        index_col=0
    )

    report = pd.read_csv(
        REPORT_FILE,
        index_col=0
    )

    metrics = pd.read_csv(METRICS_FILE)

    model_package = joblib.load(RANDOM_FOREST_MODEL)

    if isinstance(model_package, dict):
        model = model_package["model"]
        class_names = model_package["class_names"]
    else:
        model = model_package
        class_names = list(model.classes_)

    print("Evaluation data loaded successfully.")

    return confusion, report, metrics, model, class_names


# --------------------------------------------------
# 3. CONFUSION MATRIX VISUALIZATION
# --------------------------------------------------

def plot_confusion_matrix(confusion):

    matrix = confusion.values
    classes = confusion.columns.tolist()

    row_totals = matrix.sum(axis=1, keepdims=True)

    normalized = np.divide(
        matrix,
        row_totals,
        out=np.zeros_like(matrix, dtype=float),
        where=row_totals != 0
    )

    fig, ax = plt.subplots(figsize=(12, 10))

    image = ax.imshow(
        normalized,
        interpolation="nearest",
        cmap="YlGnBu",
        vmin=0,
        vmax=1
    )

    fig.colorbar(
        image,
        ax=ax,
        label="Proportion of actual class"
    )

    ax.set(
        xticks=np.arange(len(classes)),
        yticks=np.arange(len(classes)),
        xticklabels=classes,
        yticklabels=classes,
        xlabel="Predicted Land Cover",
        ylabel="Actual Land Cover",
        title="EarthInsight - Normalized Confusion Matrix"
    )

    plt.setp(
        ax.get_xticklabels(),
        rotation=45,
        ha="right",
        rotation_mode="anchor"
    )

    for i in range(len(classes)):
        for j in range(len(classes)):

            value = matrix[i, j]
            percentage = normalized[i, j] * 100

            ax.text(
                j,
                i,
                f"{value}\n{percentage:.1f}%",
                ha="center",
                va="center",
                fontsize=7,
                color="black"
            )

    fig.tight_layout()

    fig.savefig(
        CONFUSION_PLOT,
        dpi=300,
        bbox_inches="tight"
    )

    plt.close(fig)

    print("Confusion matrix saved:", CONFUSION_PLOT)


# --------------------------------------------------
# 4. CLASS-WISE PERFORMANCE
# --------------------------------------------------

def plot_class_performance(report):

    class_names = [
        name for name in report.index
        if name not in [
            "accuracy",
            "macro avg",
            "weighted avg"
        ]
    ]

    class_data = report.loc[class_names]

    columns = [
        "precision",
        "recall",
        "f1-score"
    ]

    ax = class_data[columns].plot(
        kind="bar",
        figsize=(14, 7),
        width=0.8
    )

    ax.set_title(
        "EarthInsight - Class-wise Model Performance",
        fontsize=14
    )

    ax.set_xlabel("Land Cover Classes")
    ax.set_ylabel("Score")
    ax.set_ylim(0, 1.05)

    ax.legend(
        title="Evaluation Metrics",
        loc="lower right"
    )

    ax.grid(
        axis="y",
        linestyle="--",
        alpha=0.4
    )

    plt.xticks(rotation=35, ha="right")
    plt.tight_layout()

    plt.savefig(
        CLASS_PLOT,
        dpi=300,
        bbox_inches="tight"
    )

    plt.close()

    print("Class performance saved:", CLASS_PLOT)


# --------------------------------------------------
# 5. FEATURE IMPORTANCE ANALYSIS
# --------------------------------------------------

def get_feature_names():

    names = []

    # RGB histogram features: 96
    for channel in ["Red", "Green", "Blue"]:
        for bin_number in range(32):
            names.append(
                f"{channel}_Histogram_{bin_number}"
            )

    # RGB statistical features: 15
    for channel in ["Red", "Green", "Blue"]:
        for statistic in [
            "Mean",
            "Std",
            "Min",
            "Max",
            "Median"
        ]:
            names.append(f"{channel}_{statistic}")

    # Grayscale histogram: 32
    for bin_number in range(32):
        names.append(f"Gray_Histogram_{bin_number}")

    # Gradient orientation histogram: 16
    for bin_number in range(16):
        names.append(f"Gradient_Orientation_{bin_number}")

    # Texture features: 3
    names.extend([
        "Gradient_Mean",
        "Gradient_Std",
        "Gradient_Max"
    ])

    return names


def plot_feature_importance(model):

    importance = model.feature_importances_

    feature_names = get_feature_names()

    if len(importance) != len(feature_names):

        feature_names = [
            f"Feature_{i}"
            for i in range(len(importance))
        ]

    importance_df = pd.DataFrame({
        "Feature": feature_names,
        "Importance": importance
    })

    importance_df = importance_df.sort_values(
        "Importance",
        ascending=False
    )

    top_features = importance_df.head(20).sort_values(
        "Importance",
        ascending=True
    )

    fig, ax = plt.subplots(figsize=(12, 8))

    ax.barh(
        top_features["Feature"],
        top_features["Importance"]
    )

    ax.set_title(
        "Top 20 Important Features - Random Forest"
    )

    ax.set_xlabel("Feature Importance")
    ax.set_ylabel("Extracted Features")

    ax.grid(
        axis="x",
        linestyle="--",
        alpha=0.4
    )

    fig.tight_layout()

    fig.savefig(
        FEATURE_PLOT,
        dpi=300,
        bbox_inches="tight"
    )

    plt.close(fig)

    importance_df.to_csv(
        OUTPUT_DIR / "feature_importance.csv",
        index=False
    )

    print("Feature importance saved:", FEATURE_PLOT)


# --------------------------------------------------
# 6. OVERALL PERFORMANCE
# --------------------------------------------------

def plot_overall_performance(metrics):

    metric_names = [
        "Accuracy",
        "Precision",
        "Recall",
        "F1_Score"
    ]

    values = [
        float(metrics.iloc[0][name])
        for name in metric_names
    ]

    fig, ax = plt.subplots(figsize=(9, 6))

    bars = ax.bar(
        metric_names,
        values
    )

    ax.set_title(
        "EarthInsight - Overall Model Performance"
    )

    ax.set_ylabel("Score")
    ax.set_ylim(0, 1.05)

    ax.grid(
        axis="y",
        linestyle="--",
        alpha=0.4
    )

    for bar, value in zip(bars, values):

        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.02,
            f"{value:.2%}",
            ha="center",
            fontsize=10
        )

    fig.tight_layout()

    fig.savefig(
        METRICS_PLOT,
        dpi=300,
        bbox_inches="tight"
    )

    plt.close(fig)

    print("Overall performance saved:", METRICS_PLOT)


# --------------------------------------------------
# 7. MAIN EVALUATION
# --------------------------------------------------

def main():

    print("\n")
    print("=" * 55)
    print("       EARTHINSIGHT - MODEL EVALUATION")
    print("=" * 55)

    confusion, report, metrics, model, class_names = (
        load_evaluation_data()
    )

    plot_confusion_matrix(confusion)

    plot_class_performance(report)

    plot_feature_importance(model)

    plot_overall_performance(metrics)

    print("\nEVALUATION COMPLETED SUCCESSFULLY")
    print("=" * 55)

    print("\nGenerated research figures:")

    for file_path in [
        CONFUSION_PLOT,
        CLASS_PLOT,
        FEATURE_PLOT,
        METRICS_PLOT
    ]:
        print(file_path)


if __name__ == "__main__":
    main()
