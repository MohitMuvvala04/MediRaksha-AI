"""
MediRaksha AI - Simulated Data Generator

Generates:
1. Healthcare facility reference data
2. Medicine reference data
3. 90 days of daily consumption history
4. Batch-level inventory and expiry data

All operational data is simulated.
"""

from datetime import date, timedelta

import numpy as np
import pandas as pd

from app.config import DATA_DIR, HISTORY_DAYS
from app.data.reference import FACILITIES, MEDICINES


RANDOM_SEED = 42
rng = np.random.default_rng(RANDOM_SEED)


# --------------------------------------------------
# 1. Generate daily consumption history
# --------------------------------------------------

def generate_consumption():

    records = []

    end_date = date.today()

    facility_multipliers = {
        "FAC001": 2.0,
        "FAC002": 0.0,  # Warehouse: no local consumption
        "FAC003": 1.0,
        "FAC004": 0.7,
        "FAC005": 1.2,
        "FAC006": 0.9,
        "FAC007": 0.6,
        "FAC008": 1.1,
    }

    medicine_base_demand = {
        "MED001": 20,
        "MED002": 8,
        "MED003": 12,
        "MED004": 10,
        "MED005": 15,
        "MED006": 12,
        "MED007": 3,
        "MED008": 4,
        "MED009": 15,
        "MED010": 6,
        "MED011": 4,
        "MED012": 2,
        "MED013": 3,
        "MED014": 8,
        "MED015": 10,
    }

    for facility in FACILITIES:

        facility_id = facility["id"]
        multiplier = facility_multipliers[facility_id]

        for medicine in MEDICINES:

            medicine_id = medicine["id"]

            base_demand = (
                medicine_base_demand[medicine_id] * multiplier
            )

            for day_number in range(HISTORY_DAYS):

                current_date = (
                    end_date - timedelta(
                        days=HISTORY_DAYS - 1 - day_number
                    )
                )

                weekday_factor = (
                    1.15 if current_date.weekday() < 5 else 0.85
                )

                trend_factor = 1 + (day_number * 0.0008)

                seasonal_factor = (
                    1.1
                    if current_date.month in [6, 7, 8]
                    else 1.0
                )

                expected_demand = (
                    base_demand
                    * weekday_factor
                    * trend_factor
                    * seasonal_factor
                )

                quantity = max(
                    0,
                    int(
                        rng.poisson(
                            max(expected_demand, 0.1)
                        )
                    )
                )

                # Warehouse does not consume medicines.
                if facility_id == "FAC002":
                    quantity = 0

                # ------------------------------------------
                # CONTROLLED DEMONSTRATION: PATAMATA
                # ------------------------------------------
                # FAC003 consumes exactly 1.25 units/day
                # of Paracetamol during the last 28 days.
                #
                # Pattern: 1, 2, 1, 1
                # Average: 1.25 units/day

                if (
                    facility_id == "FAC003"
                    and medicine_id == "MED001"
                    and day_number >= HISTORY_DAYS - 28
                ):

                    pattern = [1, 2, 1, 1]

                    quantity = pattern[
                        (day_number - (HISTORY_DAYS - 28)) % 4
                    ]

                # ------------------------------------------
                # CONTROLLED DEMONSTRATION: GANNAVARAM
                # ------------------------------------------
                # Keep its Paracetamol demand lower than
                # Patamata so that Patamata receives
                # higher redistribution priority.

                if (
                    facility_id == "FAC005"
                    and medicine_id == "MED001"
                    and day_number >= HISTORY_DAYS - 28
                ):

                    pattern = [0, 1, 0, 0]

                    quantity = pattern[
                        (day_number - (HISTORY_DAYS - 28)) % 4
                    ]

                records.append({
                    "date": current_date.isoformat(),
                    "facility_id": facility_id,
                    "medicine_id": medicine_id,
                    "consumed_quantity": quantity,
                })

    return pd.DataFrame(records)


# --------------------------------------------------
# 2. Generate batch-level inventory
# --------------------------------------------------

def generate_inventory():

    records = []

    today = date.today()

    for facility in FACILITIES:

        facility_id = facility["id"]

        for medicine in MEDICINES:

            medicine_id = medicine["id"]

            # Demonstration scenario:
            # FAC003 has only 5 units of MED001.

            if facility_id == "FAC003" and medicine_id == "MED001":

                records.append({
                    "batch_id": "BATCH-DEMO-001",
                    "facility_id": facility_id,
                    "medicine_id": medicine_id,
                    "quantity": 5,
                    "expiry_date": (
                        today + timedelta(days=180)
                    ).isoformat(),
                    "received_date": (
                        today - timedelta(days=30)
                    ).isoformat(),
                })

                continue

            # Demonstration scenario:
            # FAC002 has 100 units of MED001.
            # Batch expires in 45 days.
            # 30 units are protected as warehouse reserve.
            # Maximum potential transferable stock: 70 units.

            if facility_id == "FAC002" and medicine_id == "MED001":

                records.append({
                    "batch_id": "BATCH-DEMO-002",
                    "facility_id": facility_id,
                    "medicine_id": medicine_id,
                    "quantity": 100,
                    "expiry_date": (
                        today + timedelta(days=45)
                    ).isoformat(),
                    "received_date": (
                        today - timedelta(days=45)
                    ).isoformat(),
                })

                continue

            total_quantity = int(
                rng.integers(50, 500)
            )

            batch_count = int(
                rng.integers(1, 4)
            )

            quantities = rng.multinomial(
                total_quantity,
                np.ones(batch_count) / batch_count
            )

            for batch_number, quantity in enumerate(
                quantities, start=1
            ):

                expiry_days = int(
                    rng.integers(20, 540)
                )

                expiry_date = (
                    today + timedelta(days=expiry_days)
                )

                received_date = (
                    today - timedelta(
                        days=int(rng.integers(10, 120))
                    )
                )

                records.append({
                    "batch_id": (
                        f"BATCH-{facility_id}-"
                        f"{medicine_id}-{batch_number}"
                    ),
                    "facility_id": facility_id,
                    "medicine_id": medicine_id,
                    "quantity": int(quantity),
                    "expiry_date": expiry_date.isoformat(),
                    "received_date": received_date.isoformat(),
                })

    return pd.DataFrame(records)


# --------------------------------------------------
# 3. Save generated datasets
# --------------------------------------------------

def generate_all_data():

    DATA_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    facilities_df = pd.DataFrame(FACILITIES)

    medicines_df = pd.DataFrame(MEDICINES)

    consumption_df = generate_consumption()

    inventory_df = generate_inventory()

    facilities_df.to_csv(
        DATA_DIR / "facilities.csv",
        index=False
    )

    medicines_df.to_csv(
        DATA_DIR / "medicines.csv",
        index=False
    )

    consumption_df.to_csv(
        DATA_DIR / "consumption_history.csv",
        index=False
    )

    inventory_df.to_csv(
        DATA_DIR / "inventory_batches.csv",
        index=False
    )

    # Calculate demonstration demand averages.

    demo_demand = consumption_df[
        (consumption_df["medicine_id"] == "MED001")
        & (
            consumption_df["facility_id"].isin(
                ["FAC003", "FAC005"]
            )
        )
    ].copy()

    demo_demand["date"] = pd.to_datetime(
        demo_demand["date"]
    )

    recent_start = (
        pd.Timestamp.today().normalize()
        - pd.Timedelta(days=27)
    )

    demo_demand = demo_demand[
        demo_demand["date"] >= recent_start
    ]

    demand_summary = (
        demo_demand.groupby("facility_id")[
            "consumed_quantity"
        ].mean()
    )

    print("\n======================================")
    print("       MEDIRAKSHA AI DATA ENGINE")
    print("======================================")

    print(f"Facilities generated: {len(facilities_df)}")
    print(f"Medicines generated: {len(medicines_df)}")
    print(f"Consumption records: {len(consumption_df)}")
    print(f"Inventory batches: {len(inventory_df)}")

    print("\nWarehouse consumption:", int(
        consumption_df[
            consumption_df["facility_id"] == "FAC002"
        ]["consumed_quantity"].sum()
    ))

    print("\nDemonstration demand (MED001):")

    print(
        "FAC003 Patamata:",
        round(demand_summary.get("FAC003", 0), 2),
        "units/day"
    )

    print(
        "FAC005 Gannavaram:",
        round(demand_summary.get("FAC005", 0), 2),
        "units/day"
    )

    print("\nGenerated demonstration inventory:")
    print("FAC003 - MED001: 5 units")
    print("FAC002 - MED001: 100 units")
    print("Warehouse protected reserve: 30 units")
    print("Maximum potential transfer: 70 units")

    print("\nData directory:")
    print(DATA_DIR)

    print("\nData generation completed successfully!")


if __name__ == "__main__":
    generate_all_data()