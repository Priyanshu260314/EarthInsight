import sys
import subprocess
from pathlib import Path
from datetime import datetime


# 1. PROJECT CONFIGURATION

BASE_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = BASE_DIR / "src"

# Research pipeline execution order
PIPELINE = [
    ("Satellite Data Inspection", "satellite.py"),
    ("Satellite Preprocessing", "preprocessing.py"),
    ("Spectral Index Analysis", "spectral_analysis.py"),
    ("Vegetation Detection", "vegetation_detection.py"),
    ("Satellite Visualization", "visualization.py")
]


# 2. PIPELINE EXECUTION

def execute_module(module_name, filename):

    module_path = SRC_DIR / filename

    if not module_path.exists():
        print(f"\nERROR: Module not found: {module_path}")
        return False

    print("\n")
    print("=" * 60)
    print(f"RUNNING: {module_name}")
    print("=" * 60)

    try:

        result = subprocess.run(
            [sys.executable, str(module_path)],
            cwd=BASE_DIR,
            check=True
        )

        print(f"\nSUCCESS: {module_name}")
        return True

    except subprocess.CalledProcessError as error:

        print(f"\nFAILED: {module_name}")
        print("Exit code:", error.returncode)

        return False

    except Exception as error:

        print(f"\nUNEXPECTED ERROR: {error}")
        return False


# 3. RESEARCH PIPELINE----

def run_pipeline():

    start_time = datetime.now()

    print("\n")
    print("=" * 60)
    print("       EARTHINSIGHT")
    print("       INTELLIGENT EARTH OBSERVATION SYSTEM")
    print("=" * 60)

    print("Study Area : Wuhan, China")
    print("Satellite  : Sentinel-2")
    print("Product    : Level-2A")
    print("Started    :", start_time.strftime("%Y-%m-%d %H:%M:%S"))

    successful_modules = []
    failed_modules = []

    # Execute modules in sequence
    for module_name, filename in PIPELINE:

        success = execute_module(module_name, filename)

        if success:
            successful_modules.append(module_name)
        else:
            failed_modules.append(module_name)
            print("\nPipeline stopped because a module failed.")
            break


    # 4. FINAL SUMMARY
   
    end_time = datetime.now()
    duration = (end_time - start_time).total_seconds()

    print("\n")
    print("=" * 60)
    print("       EARTHINSIGHT PIPELINE SUMMARY")
    print("=" * 60)

    print("\nSuccessful modules:")

    for module in successful_modules:
        print("[SUCCESS]", module)

    if failed_modules:

        print("\nFailed modules:")

        for module in failed_modules:
            print("[FAILED]", module)

    print(f"\nExecution time: {duration:.2f} seconds")

    if not failed_modules:

        print("\nEARTHINSIGHT PIPELINE COMPLETED SUCCESSFULLY")

    else:

        print("\nEARTHINSIGHT PIPELINE INCOMPLETE")

    print("\nCheck the outputs folder for generated results.")

# 5. MAIN ENTRY POINT

if __name__ == "__main__":
    run_pipeline()
