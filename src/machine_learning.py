
import os
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import joblib

from PIL import Image, ImageFile
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_score,
    recall_score,
    f1_score
)

warnings.filterwarnings("ignore")
ImageFile.LOAD_TRUNCATED_IMAGES = True

# 1. PROJECT CONFIGURATION
#-------------------------------------------------

from config import EUROSAT_DIR, RANDOM_FOREST_MODEL, OUTPUT_DIR

# Actual dataset location
DATASET_DIR = EUROSAT_DIR / "EuroSAT_RGB" / "EuroSAT_RGB"

MODEL_DIR = RANDOM_FOREST_MODEL.parent

MODEL_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

IMAGE_SIZE = (64, 64)
RANDOM_STATE = 42
TEST_SIZE = 0.20

SUPPORTED_FORMATS = {".jpg", ".jpeg", ".png"}


# 2. FEATURE EXTRACTION
#-------------------------------------------------

def extract_features(image_path):

    try:
        image = Image.open(image_path).convert("RGB")
        image = image.resize(IMAGE_SIZE)

        img = np.asarray(image, dtype=np.float32) / 255.0

        features = []

        # RGB colour histograms
        for channel in range(3):

            histogram, _ = np.histogram(
                img[:, :, channel],
                bins=32,
                range=(0, 1),
                density=True
            )

            features.extend(histogram)

        # RGB statistical features
        for channel in range(3):

            channel_data = img[:, :, channel]

            features.extend([
                np.mean(channel_data),
                np.std(channel_data),
                np.min(channel_data),
                np.max(channel_data),
                np.median(channel_data)
            ])

        # Grayscale conversion
        gray = (
            0.299 * img[:, :, 0]
            + 0.587 * img[:, :, 1]
            + 0.114 * img[:, :, 2]
        )

        # Grayscale intensity histogram
        gray_hist, _ = np.histogram(
            gray,
            bins=32,
            range=(0, 1),
            density=True
        )

        features.extend(gray_hist)

        # Texture and gradient features
        gradient_y, gradient_x = np.gradient(gray)

        magnitude = np.sqrt(
            gradient_x ** 2 + gradient_y ** 2
        )

        orientation = np.arctan2(
            gradient_y,
            gradient_x
        )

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

        # Texture statistics
        features.extend([
            np.mean(magnitude),
            np.std(magnitude),
            np.max(magnitude)
        ])

        return np.asarray(features, dtype=np.float32)

    except Exception as error:

        print(f"Skipping unreadable image: {image_path}")
        print("Reason:", error)

        return None


# 3. LOAD EUROSAT DATASET
#-------------------------------------------------

def load_dataset():

    if not DATASET_DIR.exists():

        raise FileNotFoundError(
            f"\nEuroSAT dataset not found:\n{DATASET_DIR}\n"
            "Please check the dataset folder structure."
        )

    class_names = sorted([
        folder.name
        for folder in DATASET_DIR.iterdir()
        if folder.is_dir()
        and not folder.name.startswith(".")
    ])

    if len(class_names) != 10:

        raise ValueError(
            f"Expected 10 classes, found {len(class_names)}: "
            f"{class_names}"
        )

    features = []
    labels = []

    print("\nEARTHINSIGHT - DATASET LOADING")
    print("=" * 45)

    for class_name in class_names:

        class_folder = DATASET_DIR / class_name

        image_files = sorted([
            file
            for file in class_folder.rglob("*")
            if file.is_file()
            and file.suffix.lower() in SUPPORTED_FORMATS
        ])

        print(f"{class_name}: {len(image_files)} images")

        for image_path in image_files:

            feature_vector = extract_features(image_path)

            if feature_vector is not None:

                features.append(feature_vector)
                labels.append(class_name)

    if not features:

        raise ValueError("No valid images found in EuroSAT dataset.")

    X = np.asarray(features, dtype=np.float32)
    y = np.asarray(labels)

    print("\nDataset loading completed.")
    print("Total valid images:", len(X))
    print("Number of features:", X.shape[1])
    print("Number of classes:", len(np.unique(y)))

    return X, y, class_names


# 4. TRAIN RANDOM FOREST MODEL
#-------------------------------------------------

def train_model(X, y):

    print("\nTRAINING RANDOM FOREST")
    print("=" * 45)

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=y
    )

    print("Training samples:", len(X_train))
    print("Testing samples:", len(X_test))

    model = RandomForestClassifier(
        n_estimators=150,
        max_features="sqrt",
        min_samples_leaf=2,
        class_weight="balanced",
        random_state=RANDOM_STATE,
        n_jobs=-1
    )

    start_time = time.time()

    model.fit(X_train, y_train)

    training_time = time.time() - start_time

    print("\nModel training completed.")
    print(f"Training time: {training_time:.2f} seconds")

    predictions = model.predict(X_test)

    return model, y_test, predictions, training_time, len(X_train)


# --------------------------------------------------
# 5. MODEL EVALUATION
# --------------------------------------------------

def evaluate_model(model, y_test, predictions, class_names):

    accuracy = accuracy_score(y_test, predictions)

    precision = precision_score(
        y_test,
        predictions,
        average="weighted",
        zero_division=0
    )

    recall = recall_score(
        y_test,
        predictions,
        average="weighted",
        zero_division=0
    )

    f1 = f1_score(
        y_test,
        predictions,
        average="weighted",
        zero_division=0
    )

    print("\nMODEL PERFORMANCE")
    print("=" * 45)

    print(f"Accuracy  : {accuracy:.4f}")
    print(f"Precision : {precision:.4f}")
    print(f"Recall    : {recall:.4f}")
    print(f"F1 Score  : {f1:.4f}")

    print("\nCLASSIFICATION REPORT")
    print("=" * 65)

    report = classification_report(
        y_test,
        predictions,
        labels=class_names,
        output_dict=True,
        zero_division=0
    )

    print(
        classification_report(
            y_test,
            predictions,
            labels=class_names,
            zero_division=0
        )
    )

    report_df = pd.DataFrame(report).transpose()

    report_path = OUTPUT_DIR / "classification_report.csv"
    report_df.to_csv(report_path)

    # Confusion matrix
    matrix = confusion_matrix(
        y_test,
        predictions,
        labels=class_names
    )

    matrix_df = pd.DataFrame(
        matrix,
        index=class_names,
        columns=class_names
    )

    matrix_path = OUTPUT_DIR / "confusion_matrix.csv"
    matrix_df.to_csv(matrix_path)

    # Overall metrics
    metrics_df = pd.DataFrame([{
        "Accuracy": accuracy,
        "Precision": precision,
        "Recall": recall,
        "F1_Score": f1
    }])

    metrics_path = OUTPUT_DIR / "model_metrics.csv"
    metrics_df.to_csv(metrics_path, index=False)

    print("Evaluation files saved:")
    print(report_path)
    print(matrix_path)
    print(metrics_path)

    return accuracy, precision, recall, f1


# 6. SAVE TRAINED MODEL
#-------------------------------------------------

def save_model(model, class_names):

    model_package = {
        "model": model,
        "class_names": class_names,
        "image_size": IMAGE_SIZE,
        "feature_method": "RGB histogram, statistical and gradient features",
        "model_type": "Random Forest",
        "dataset": "EuroSAT RGB"
    }

    joblib.dump(model_package, RANDOM_FOREST_MODEL)

    print("\nMODEL SAVED SUCCESSFULLY")
    print(RANDOM_FOREST_MODEL)


# 7. MAIN EXECUTION
#-------------------------------------------------

def main():

    print("\n")
    print("=" * 55)
    print("       EARTHINSIGHT - MACHINE LEARNING SYSTEM")
    print("=" * 55)

    start_time = time.time()

    # Load data
    X, y, class_names = load_dataset()

    # Train model
    model, y_test, predictions, training_time, train_count = (
        train_model(X, y)
    )

    # Evaluate
    accuracy, precision, recall, f1 = evaluate_model(
        model,
        y_test,
        predictions,
        class_names
    )

    # Save model
    save_model(model, class_names)

    total_time = time.time() - start_time

    print("\nFINAL SUMMARY")
    print("=" * 45)

    print("Study dataset       : EuroSAT RGB")
    print("Number of classes   :", len(class_names))
    print("Training samples    :", train_count)
    print("Total images        :", len(X))
    print(f"Accuracy            : {accuracy * 100:.2f}%")
    print(f"Precision           : {precision * 100:.2f}%")
    print(f"Recall              : {recall * 100:.2f}%")
    print(f"F1 Score            : {f1 * 100:.2f}%")
    print(f"Total time          : {total_time:.2f} seconds")

    print("\nEARTHINSIGHT MACHINE LEARNING COMPLETED")


if __name__ == "__main__":
    main()
