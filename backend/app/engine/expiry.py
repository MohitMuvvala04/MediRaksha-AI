
"""
MediRaksha AI - Expiry Intelligence Engine

Simulates batch-level medicine consumption using FEFO:
First Expiry, First Out.

Estimates how many units may remain unused
when each batch reaches its expiry date.
"""

from datetime import date, timedelta

import pandas as pd

from app.config import DATA_DIR


def load_data():

    inventory = pd.read_csv(
        DATA_DIR / "inventory_batches.csv"
    )

    consumption = pd.read_csv(
        DATA_DIR / "consumption_history.csv"
    )

    inventory["expiry_date"] = pd.to_datetime(
        inventory["expiry_date"]
    )

    consumption["date"] = pd.to_datetime(
        consumption["date"]
    )

    return inventory, consumption


def get_daily_demand(consumption, facility_id, medicine_id):

    today = pd.Timestamp(date.today())

    start_date = today - pd.Timedelta(days=27)

    recent = consumption[
        (consumption["facility_id"] == facility_id)
        & (consumption["medicine_id"] == medicine_id)
        & (consumption["date"] >= start_date)
        & (consumption["date"] <= today)
    ]

    return recent["consumed_quantity"].sum() / 28


def simulate_batch_expiry(group, daily_demand):

    today = date.today()

    batches = group.sort_values(
        "expiry_date"
    ).copy()

    batch_records = batches.to_dict("records")

    for batch in batch_records:
        batch["remaining"] = int(batch["quantity"])
        batch["predicted_waste"] = 0

    if daily_demand <= 0:

        for batch in batch_records:
            batch["predicted_waste"] = batch["remaining"]

        return batch_records

    last_expiry = max(
        batch["expiry_date"].date()
        for batch in batch_records
    )

    current_day = today

    while current_day <= last_expiry:

        # Consume stock using FEFO.
        demand_left = daily_demand

        for batch in batch_records:

            if demand_left <= 0:
                break

            expiry = batch["expiry_date"].date()

            if (
                expiry >= current_day
                and batch["remaining"] > 0
            ):

                used = min(
                    batch["remaining"],
                    demand_left
                )

                batch["remaining"] -= used
                demand_left -= used

        # Any remaining stock expires at the end of its expiry date.
        for batch in batch_records:

            if batch["expiry_date"].date() == current_day:

                batch["predicted_waste"] = int(
                    batch["remaining"]
                )

                batch["remaining"] = 0

        current_day += timedelta(days=1)

    return batch_records


def get_recommendation(waste, expiry_days):

    if waste <= 0:
        return "NORMAL_FEFO"

    if expiry_days <= 30:
        return "URGENT_TRANSFER_OR_USE_FIRST"

    if expiry_days <= 90:
        return "TRANSFER_SURPLUS"

    return "MONITOR_AND_USE_FIRST"


def calculate_expiry_intelligence():

    inventory, consumption = load_data()

    today = date.today()

    inventory = inventory[
        inventory["expiry_date"].dt.date >= today
    ].copy()

    results = []

    grouped = inventory.groupby(
        ["facility_id", "medicine_id"]
    )

    for (facility_id, medicine_id), group in grouped:

        daily_demand = get_daily_demand(
            consumption,
            facility_id,
            medicine_id
        )

        simulated_batches = simulate_batch_expiry(
            group,
            daily_demand
        )

        for batch in simulated_batches:

            expiry_date = batch["expiry_date"].date()

            days_to_expiry = (
                expiry_date - today
            ).days

            waste = batch["predicted_waste"]

            results.append({

                "batch_id": batch["batch_id"],

                "facility_id": facility_id,

                "medicine_id": medicine_id,

                "current_quantity": int(
                    batch["quantity"]
                ),

                "daily_demand": round(
                    daily_demand, 2
                ),

                "expiry_date": expiry_date.isoformat(),

                "days_to_expiry": days_to_expiry,

                "predicted_expiry_waste": waste,

                "expiry_risk": (
                    "HIGH" if waste > 0
                    else "LOW"
                ),

                "recommendation": get_recommendation(
                    waste,
                    days_to_expiry
                ),

            })

    result_df = pd.DataFrame(results)

    output_file = (
        DATA_DIR / "expiry_intelligence.csv"
    )

    result_df.to_csv(
        output_file,
        index=False
    )

    return result_df


if __name__ == "__main__":

    results = calculate_expiry_intelligence()

    print("\n======================================")
    print("   MEDIRAKSHA AI - EXPIRY ENGINE")
    print("======================================")

    print("\nTotal batches analysed:", len(results))

    print(
        "\nExpiry risk summary:"
    )

    print(
        results["expiry_risk"].value_counts()
    )

    print(
        "\nTotal predicted expiry waste:",
        int(results["predicted_expiry_waste"].sum()),
        "units"
    )

    print("\nTop expiry risks:")

    risky = results[
        results["predicted_expiry_waste"] > 0
    ].sort_values(
        "days_to_expiry"
    )

    print(
        risky.head(10).to_string(index=False)
    )

    print("\nSaved expiry_intelligence.csv")
