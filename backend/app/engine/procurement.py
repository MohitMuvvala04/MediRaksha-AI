import math
import pandas as pd

from app.config import (
    DATA_DIR,
    DEFAULT_SAFETY_STOCK_DAYS,
    DEFAULT_REVIEW_PERIOD_DAYS,
)


# =====================================================
# 1. DATA LOADING AND VALIDATION
# =====================================================

def load_csv(filename):
    """Load CSV files from the application data directory."""

    path = DATA_DIR / filename

    if not path.exists():
        raise FileNotFoundError(
            f"Required file not found: {path}"
        )

    return pd.read_csv(path)


def validate_columns(df, required_columns, filename):
    """Check whether required columns exist."""

    missing = set(required_columns) - set(df.columns)

    if missing:
        raise ValueError(
            f"{filename} is missing columns: {sorted(missing)}"
        )


# =====================================================
# 2. PROCUREMENT PLANNING ENGINE
# =====================================================

def generate_procurement_recommendations():

    print("\nStarting Procurement Planning Engine...")

    # -------------------------------------------------
    # LOAD DATA
    # -------------------------------------------------

    facilities = load_csv("facilities.csv")
    medicines = load_csv("medicines.csv")
    consumption = load_csv("consumption_history.csv")
    inventory = load_csv("inventory_batches.csv")
    transfers = load_csv("transfer_proposals.csv")

    # -------------------------------------------------
    # VALIDATE DATA STRUCTURE
    # -------------------------------------------------

    validate_columns(
        facilities,
        ["id", "name"],
        "facilities.csv",
    )

    validate_columns(
        medicines,
        ["id", "name", "lead_time_days"],
        "medicines.csv",
    )

    validate_columns(
        consumption,
        [
            "facility_id",
            "medicine_id",
            "date",
            "consumed_quantity",
        ],
        "consumption_history.csv",
    )

    validate_columns(
        inventory,
        [
            "facility_id",
            "medicine_id",
            "quantity",
            "expiry_date",
        ],
        "inventory_batches.csv",
    )

    validate_columns(
        transfers,
        [
            "donor_facility_id",
            "recipient_facility_id",
            "medicine_id",
            "proposed_quantity",
            "status",
        ],
        "transfer_proposals.csv",
    )

    print("All input files validated successfully.")

    # -------------------------------------------------
    # PREPARE DATA
    # -------------------------------------------------

    today = pd.Timestamp.today().normalize()

    consumption["date"] = pd.to_datetime(
        consumption["date"],
        errors="coerce",
    )

    inventory["expiry_date"] = pd.to_datetime(
        inventory["expiry_date"],
        errors="coerce",
    )

    consumption["consumed_quantity"] = pd.to_numeric(
        consumption["consumed_quantity"],
        errors="coerce",
    ).fillna(0)

    inventory["quantity"] = pd.to_numeric(
        inventory["quantity"],
        errors="coerce",
    ).fillna(0)

    transfers["proposed_quantity"] = pd.to_numeric(
        transfers["proposed_quantity"],
        errors="coerce",
    ).fillna(0)

    transfers["status"] = (
        transfers["status"]
        .astype(str)
        .str.strip()
        .str.upper()
    )

    # -------------------------------------------------
    # 3. CALCULATE AVERAGE DAILY DEMAND
    # -------------------------------------------------

    print("\nCalculating medicine demand...")

    recent_start = today - pd.Timedelta(days=27)

    recent_consumption = consumption[
        (consumption["date"] >= recent_start)
        & (consumption["date"] < today + pd.Timedelta(days=1))
    ]

    demand_summary = (
        recent_consumption
        .groupby(
            ["facility_id", "medicine_id"]
        )["consumed_quantity"]
        .sum()
        .reset_index()
    )

    demand_summary["average_daily_demand"] = (
        demand_summary["consumed_quantity"] / 28
    )

    print(
        "Demand records analysed:",
        len(demand_summary),
    )

    # -------------------------------------------------
    # 4. CALCULATE AVAILABLE INVENTORY
    # -------------------------------------------------

    print("\nCalculating available inventory...")

    usable_inventory = inventory[
        inventory["expiry_date"].notna()
        & (inventory["expiry_date"] >= today)
    ].copy()

    stock_summary = (
        usable_inventory
        .groupby(
            ["facility_id", "medicine_id"]
        )["quantity"]
        .sum()
        .reset_index()
        .rename(
            columns={
                "quantity": "current_stock"
            }
        )
    )

    # -------------------------------------------------
    # 5. PROCESS APPROVED TRANSFERS
    # -------------------------------------------------

    print("\nChecking approved transfers...")

    # Pending proposals are NOT treated as available stock.
    approved_transfers = transfers[
        transfers["status"] == "APPROVED"
    ].copy()

    # Incoming approved transfers
    incoming = (
        approved_transfers
        .groupby(
            [
                "recipient_facility_id",
                "medicine_id",
            ]
        )["proposed_quantity"]
        .sum()
        .reset_index()
        .rename(
            columns={
                "recipient_facility_id": "facility_id",
                "proposed_quantity": "approved_incoming_transfers",
            }
        )
    )

    # Outgoing approved transfers
    outgoing = (
        approved_transfers
        .groupby(
            [
                "donor_facility_id",
                "medicine_id",
            ]
        )["proposed_quantity"]
        .sum()
        .reset_index()
        .rename(
            columns={
                "donor_facility_id": "facility_id",
                "proposed_quantity": "approved_outgoing_transfers",
            }
        )
    )

    print(
        "Approved transfer proposals:",
        len(approved_transfers),
    )

    print(
        "Pending transfer proposals:",
        int((transfers["status"] == "PENDING_APPROVAL").sum()),
    )

    # -------------------------------------------------
    # 6. GENERATE PROCUREMENT RECOMMENDATIONS
    # -------------------------------------------------

    print("\nGenerating procurement recommendations...")

    recommendations = []

    safety_days = DEFAULT_SAFETY_STOCK_DAYS
    review_days = DEFAULT_REVIEW_PERIOD_DAYS

    for _, facility in facilities.iterrows():

        facility_id = facility["id"]
        facility_name = facility["name"]

        for _, medicine in medicines.iterrows():

            medicine_id = medicine["id"]
            medicine_name = medicine["name"]

            lead_time = int(
                float(medicine["lead_time_days"])
            )

            # -----------------------------------------
            # FIND AVERAGE DAILY DEMAND
            # -----------------------------------------

            demand_row = demand_summary[
                (demand_summary["facility_id"] == facility_id)
                & (demand_summary["medicine_id"] == medicine_id)
            ]

            if demand_row.empty:
                daily_demand = 0.0
            else:
                daily_demand = float(
                    demand_row.iloc[0]["average_daily_demand"]
                )

            # -----------------------------------------
            # FIND CURRENT STOCK
            # -----------------------------------------

            stock_row = stock_summary[
                (stock_summary["facility_id"] == facility_id)
                & (stock_summary["medicine_id"] == medicine_id)
            ]

            if stock_row.empty:
                current_stock = 0.0
            else:
                current_stock = float(
                    stock_row.iloc[0]["current_stock"]
                )

            # -----------------------------------------
            # FIND APPROVED INCOMING TRANSFERS
            # -----------------------------------------

            incoming_row = incoming[
                (incoming["facility_id"] == facility_id)
                & (incoming["medicine_id"] == medicine_id)
            ]

            incoming_quantity = (
                float(
                    incoming_row.iloc[0][
                        "approved_incoming_transfers"
                    ]
                )
                if not incoming_row.empty
                else 0.0
            )

            # -----------------------------------------
            # FIND APPROVED OUTGOING TRANSFERS
            # -----------------------------------------

            outgoing_row = outgoing[
                (outgoing["facility_id"] == facility_id)
                & (outgoing["medicine_id"] == medicine_id)
            ]

            outgoing_quantity = (
                float(
                    outgoing_row.iloc[0][
                        "approved_outgoing_transfers"
                    ]
                )
                if not outgoing_row.empty
                else 0.0
            )

            # -----------------------------------------
            # CALCULATE INVENTORY POSITION
            # -----------------------------------------

            inventory_position = max(
                0,
                current_stock
                + incoming_quantity
                - outgoing_quantity,
            )

            # -----------------------------------------
            # HANDLE ZERO DEMAND
            # -----------------------------------------

            if daily_demand <= 0:

                recommendations.append({

                    "facility_id": facility_id,
                    "facility_name": facility_name,

                    "medicine_id": medicine_id,
                    "medicine_name": medicine_name,

                    "current_stock": round(current_stock, 2),
                    "average_daily_demand": 0,

                    "lead_time_days": lead_time,
                    "safety_stock_days": safety_days,
                    "review_period_days": review_days,

                    "reorder_point": 0,
                    "target_stock": 0,

                    "approved_incoming_transfers": incoming_quantity,
                    "approved_outgoing_transfers": outgoing_quantity,

                    "inventory_position": round(
                        inventory_position, 2
                    ),

                    "recommended_order_quantity": 0,

                    "procurement_status": "NO_DEMAND",
                })

                continue

            # -----------------------------------------
            # REORDER POINT CALCULATION
            # -----------------------------------------

            reorder_point = daily_demand * (
                lead_time + safety_days
            )

            # -----------------------------------------
            # TARGET STOCK CALCULATION
            # -----------------------------------------

            target_stock = daily_demand * (
                lead_time
                + safety_days
                + review_days
            )

            # -----------------------------------------
            # PROCUREMENT DECISION
            # -----------------------------------------

            if inventory_position <= reorder_point:

                order_quantity = math.ceil(
                    max(
                        0,
                        target_stock - inventory_position,
                    )
                )

                status = "REORDER_NOW"

            elif inventory_position < target_stock:

                order_quantity = 0

                status = "MONITOR"

            else:

                order_quantity = 0

                status = "STOCK_SUFFICIENT"

            # -----------------------------------------
            # SAVE RECOMMENDATION
            # -----------------------------------------

            recommendations.append({

                "facility_id": facility_id,
                "facility_name": facility_name,

                "medicine_id": medicine_id,
                "medicine_name": medicine_name,

                "current_stock": round(
                    current_stock, 2
                ),

                "average_daily_demand": round(
                    daily_demand, 2
                ),

                "lead_time_days": lead_time,
                "safety_stock_days": safety_days,
                "review_period_days": review_days,

                "reorder_point": round(
                    reorder_point, 2
                ),

                "target_stock": round(
                    target_stock, 2
                ),

                "approved_incoming_transfers": round(
                    incoming_quantity, 2
                ),

                "approved_outgoing_transfers": round(
                    outgoing_quantity, 2
                ),

                "inventory_position": round(
                    inventory_position, 2
                ),

                "recommended_order_quantity": order_quantity,

                "procurement_status": status,
            })

    # -------------------------------------------------
    # 7. CREATE OUTPUT DATAFRAME
    # -------------------------------------------------

    result = pd.DataFrame(recommendations)

    status_order = {
        "REORDER_NOW": 0,
        "MONITOR": 1,
        "STOCK_SUFFICIENT": 2,
        "NO_DEMAND": 3,
    }

    result["sort_order"] = (
        result["procurement_status"].map(status_order)
    )

    result = result.sort_values(
        by=[
            "sort_order",
            "recommended_order_quantity",
        ],
        ascending=[
            True,
            False,
        ],
    )

    result = result.drop(
        columns=["sort_order"]
    )

    # -------------------------------------------------
    # 8. SAVE PROCUREMENT CSV
    # -------------------------------------------------

    output_path = (
        DATA_DIR / "procurement_recommendations.csv"
    )

    result.to_csv(
        output_path,
        index=False,
    )

    # -------------------------------------------------
    # 9. DISPLAY PROCUREMENT SUMMARY
    # -------------------------------------------------

    print("\n" + "=" * 55)
    print("       PROCUREMENT PLANNING SUMMARY")
    print("=" * 55)

    print(
        "\nTotal facility-medicine records:",
        len(result),
    )

    print("\nProcurement status:")

    print(
        result["procurement_status"]
        .value_counts()
        .to_string()
    )

    reorder_records = result[
        result["procurement_status"] == "REORDER_NOW"
    ]

    total_order_quantity = int(
        reorder_records[
            "recommended_order_quantity"
        ].sum()
    )

    print(
        "\nTotal recommended procurement units:",
        total_order_quantity,
    )

    print("\nTop procurement recommendations:")

    if not reorder_records.empty:

        print(
            reorder_records[
                [
                    "facility_name",
                    "medicine_name",
                    "current_stock",
                    "average_daily_demand",
                    "reorder_point",
                    "recommended_order_quantity",
                ]
            ]
            .head(10)
            .to_string(index=False)
        )

    else:

        print(
            "No immediate procurement recommendations."
        )

    print("\nOutput file:")
    print(output_path)

    print("\nProcurement Planning Engine completed successfully!")

    print("=" * 55)


# =====================================================
# 10. EXECUTION
# =====================================================

if __name__ == "__main__":

    generate_procurement_recommendations()