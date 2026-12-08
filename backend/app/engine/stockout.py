from datetime import date, timedelta
from pathlib import Path
import math

import pandas as pd

from app.config import (
    DATA_DIR,
    CRITICAL_STOCK_DAYS,
    WARNING_STOCK_DAYS,
)


def load_data():
    """Load generated consumption and inventory datasets."""

    consumption = pd.read_csv(
        DATA_DIR / "consumption_history.csv"
    )

    inventory = pd.read_csv(
        DATA_DIR / "inventory_batches.csv"
    )

    consumption["date"] = pd.to_datetime(
        consumption["date"]
    )

    inventory["expiry_date"] = pd.to_datetime(
        inventory["expiry_date"]
    )

    return consumption, inventory


def calculate_risk(days_remaining):
    """Classify inventory risk."""

    if days_remaining < CRITICAL_STOCK_DAYS:
        return "CRITICAL"

    elif days_remaining <= WARNING_STOCK_DAYS:
        return "WARNING"

    return "SAFE"


def calculate_stockout_predictions():

    consumption, inventory = load_data()

    today = pd.Timestamp(date.today())

    # Consider only consumption from the last 27 days.
    recent_start = today - pd.Timedelta(days=27)

    recent_consumption = consumption[
        consumption["date"] >= recent_start
    ]

    results = []

    grouped = recent_consumption.groupby(
        ["facility_id", "medicine_id"]
    )

    for (facility_id, medicine_id), group in grouped:

        # Calculate average consumption per calendar day.
        daily_demand = (
            group["consumed_quantity"].sum() / 28
        )

        # Find non-expired available stock (consistent >= today boundary).
        matching_stock = inventory[
            (inventory["facility_id"] == facility_id)
            & (inventory["medicine_id"] == medicine_id)
            & (inventory["expiry_date"] >= today)
        ]

        available_stock = int(
            matching_stock["quantity"].sum()
        )

        if daily_demand > 0:

            days_remaining = (
                available_stock / daily_demand
            )

            runout_days = math.ceil(days_remaining)

            predicted_stockout = (
                date.today() + timedelta(days=runout_days)
            )

        else:

            days_remaining = None
            predicted_stockout = None

        risk = (
            calculate_risk(days_remaining)
            if days_remaining is not None
            else "NO_DEMAND"
        )

        results.append({

            "facility_id": facility_id,

            "medicine_id": medicine_id,

            "available_stock": available_stock,

            "average_daily_demand": round(
                daily_demand, 2
            ),

            "days_of_stock": (
                round(days_remaining, 2)
                if days_remaining is not None
                else None
            ),

            "predicted_stockout_date": (
                predicted_stockout.isoformat()
                if predicted_stockout
                else None
            ),

            "risk_level": risk,

        })

    result_df = pd.DataFrame(results)

    output_file = DATA_DIR / "stockout_predictions.csv"

    result_df.to_csv(
        output_file,
        index=False
    )

    return result_df


if __name__ == "__main__":

    predictions = calculate_stockout_predictions()

    print("\n======================================")
    print("    MEDIRAKSHA AI - STOCKOUT ENGINE")
    print("======================================")

    print(
        "\nRisk summary:"
    )

    print(
        predictions["risk_level"].value_counts()
    )

    print("\nDemonstration scenario:")

    demo = predictions[
        (predictions["facility_id"] == "FAC003")
        & (predictions["medicine_id"] == "MED001")
    ]

    print(
        demo.to_string(index=False)
    )

    print("\nSaved stockout_predictions.csv")