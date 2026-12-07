from pathlib import Path
import pandas as pd

DATA_DIR = Path("app/data")

csv_files = [
    "facilities.csv",
    "medicines.csv",
    "consumption_history.csv",
    "inventory_batches.csv",
    "stockout_predictions.csv",
    "expiry_intelligence.csv",
    "transfer_proposals.csv",
    "procurement_recommendations.csv",
    "demand_forecasts.csv",
]

print("\nMEDIRAKSHA AI - CSV DATA INSPECTION")
print("=" * 60)

for filename in csv_files:
    file_path = DATA_DIR / filename

    print(f"\nFile: {filename}")

    if not file_path.exists():
        print("STATUS: FILE NOT FOUND")
        continue

    try:
        df = pd.read_csv(file_path)

        print("Rows:", len(df))
        print("Columns:", list(df.columns))

    except Exception as error:
        print("ERROR:", error)

print("\nCSV inspection completed.")