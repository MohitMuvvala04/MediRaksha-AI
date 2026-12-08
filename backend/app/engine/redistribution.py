import math
import uuid
from datetime import date, timedelta

import pandas as pd

from app.config import (
    DATA_DIR,
    MAX_TRANSFER_DISTANCE_KM,
    MAX_TRANSFER_TIME_HOURS,
    MINIMUM_SHELF_LIFE_ON_ARRIVAL_DAYS,
    MINIMUM_TRANSFER_QUANTITY,
    ROAD_DISTANCE_FACTOR,
    AVERAGE_TRANSPORT_SPEED_KMPH,
    LOADING_TIME_HOURS,
    ESTIMATED_ARRIVAL_DAYS,
    WAREHOUSE_RESERVE_PERCENTAGE,
    DEFAULT_SAFETY_STOCK_DAYS,
)


# =====================================================
# REPLENISHMENT CONFIGURATION
# =====================================================

TARGET_REPLENISHMENT_DAYS = 14


# =====================================================
# HELPER FUNCTIONS
# =====================================================

def parse_bool(value):
    """Safely interpret boolean values from CSV files."""

    if isinstance(value, bool):
        return value

    return str(value).strip().lower() in {
        "true", "1", "yes", "y"
    }


def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculate straight-line distance in kilometres."""

    radius = 6371

    lat1, lon1, lat2, lon2 = map(
        math.radians,
        [lat1, lon1, lat2, lon2]
    )

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    a = max(0, min(1, a))

    return radius * 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a)
    )


def calculate_road_distance(lat1, lon1, lat2, lon2):
    """Estimate road distance using a configurable road factor."""

    distance = haversine_distance(
        lat1, lon1, lat2, lon2
    )

    return distance * ROAD_DISTANCE_FACTOR


def calculate_travel_time(distance_km):
    """Estimate transport time including loading."""

    if AVERAGE_TRANSPORT_SPEED_KMPH <= 0:
        raise ValueError("Transport speed must be positive.")

    return (
        distance_km / AVERAGE_TRANSPORT_SPEED_KMPH
    ) + LOADING_TIME_HOURS


def calculate_expiry_feasible_quantity(
    recipient_stock,
    daily_demand,
    arrival_date,
    batch_expiry
):
    """
    Estimate the additional units a recipient can consume
    before the transferred batch expires.

    Assumption:
    Existing recipient stock is consumed before the
    newly transferred batch.
    """

    days_available = (
        batch_expiry - arrival_date
    ).days

    if days_available <= 0 or daily_demand <= 0:
        return 0

    # Estimate existing stock remaining on arrival.
    stock_at_arrival = max(
        0,
        recipient_stock
        - (daily_demand * ESTIMATED_ARRIVAL_DAYS)
    )

    # Estimated demand before the batch expires.
    consumption_capacity = (
        daily_demand * days_available
    )

    # Additional units that can be consumed.
    transferable_capacity = max(
        0,
        math.floor(
            consumption_capacity - stock_at_arrival
        )
    )

    return transferable_capacity


# =====================================================
# LOAD AND VALIDATE DATA
# =====================================================

def load_data():

    files = {
        "facilities": "facilities.csv",
        "medicines": "medicines.csv",
        "inventory": "inventory_batches.csv",
        "stockout": "stockout_predictions.csv",
        "expiry": "expiry_intelligence.csv",
    }

    data = {}

    for key, filename in files.items():

        path = DATA_DIR / filename

        if not path.exists():
            raise FileNotFoundError(
                f"Required file not found: {path}"
            )

        data[key] = pd.read_csv(path)

    return data


def validate_data(data):

    required_columns = {
        "facilities": {
            "id", "name", "latitude",
            "longitude", "is_warehouse"
        },
        "medicines": {
            "id", "name", "lead_time_days"
        },
        "inventory": {
            "batch_id", "facility_id",
            "medicine_id", "quantity", "expiry_date"
        },
        "stockout": {
            "facility_id", "medicine_id",
            "available_stock", "average_daily_demand",
            "days_of_stock", "risk_level"
        },
        "expiry": {
            "batch_id", "expiry_date",
            "predicted_expiry_waste"
        },
    }

    for key, required in required_columns.items():

        missing = required - set(data[key].columns)

        if missing:
            raise ValueError(
                f"{key}.csv is missing columns: "
                f"{sorted(missing)}"
            )

    if data["facilities"]["id"].duplicated().any():
        raise ValueError("Duplicate facility IDs found.")

    if data["medicines"]["id"].duplicated().any():
        raise ValueError("Duplicate medicine IDs found.")

    if data["inventory"]["batch_id"].duplicated().any():
        raise ValueError("Duplicate batch IDs found.")

    for column in ["latitude", "longitude"]:
        if not pd.to_numeric(
            data["facilities"][column],
            errors="coerce"
        ).notna().all():
            raise ValueError(
                f"Invalid facility coordinates: {column}"
            )

    if (
        pd.to_numeric(
            data["inventory"]["quantity"],
            errors="coerce"
        ).isna().any()
        or (data["inventory"]["quantity"] < 0).any()
    ):
        raise ValueError("Invalid inventory quantities.")

    return True


# =====================================================
# MAIN REDISTRIBUTION ENGINE
# =====================================================

def generate_transfer_proposals():

    data = load_data()

    validate_data(data)

    facilities = data["facilities"].copy()
    medicines = data["medicines"].copy()
    inventory = data["inventory"].copy()
    stockout = data["stockout"].copy()
    expiry = data["expiry"].copy()

    today = date.today()

    # -------------------------------------------------
    # DATE AND NUMERIC CONVERSIONS
    # -------------------------------------------------

    inventory["expiry_date"] = pd.to_datetime(
        inventory["expiry_date"],
        errors="coerce"
    )

    expiry["expiry_date"] = pd.to_datetime(
        expiry["expiry_date"],
        errors="coerce"
    )

    inventory["quantity"] = pd.to_numeric(
        inventory["quantity"],
        errors="coerce"
    ).fillna(0)

    stockout["available_stock"] = pd.to_numeric(
        stockout["available_stock"],
        errors="coerce"
    ).fillna(0)

    stockout["average_daily_demand"] = pd.to_numeric(
        stockout["average_daily_demand"],
        errors="coerce"
    ).fillna(0)

    stockout["days_of_stock"] = pd.to_numeric(
        stockout["days_of_stock"],
        errors="coerce"
    )

    facilities["is_warehouse"] = (
        facilities["is_warehouse"].apply(parse_bool)
    )

    if inventory["expiry_date"].isna().any():
        raise ValueError(
            "Invalid expiry dates found in inventory_batches.csv"
        )

    # -------------------------------------------------
    # REMOVE EXPIRED INVENTORY FROM PLANNING
    # -------------------------------------------------

    inventory = inventory[
        inventory["expiry_date"].dt.date >= today
    ].copy()

    # -------------------------------------------------
    # TRACK INITIAL AND REMAINING STOCK
    # -------------------------------------------------

    initial_stock = (
        stockout
        .set_index(["facility_id", "medicine_id"])
        ["available_stock"]
        .to_dict()
    )

    remaining_stock = initial_stock.copy()

    batch_remaining = {
        row["batch_id"]: int(row["quantity"])
        for _, row in inventory.iterrows()
    }

    # -------------------------------------------------
    # PROTECT DONOR RESERVES
    # -------------------------------------------------

    donor_transfer_limits = {}

    for _, facility in facilities.iterrows():

        facility_id = facility["id"]

        for medicine_id in medicines["id"]:

            original_quantity = initial_stock.get(
                (facility_id, medicine_id),
                0
            )

            if original_quantity <= 0:
                continue

            if facility["is_warehouse"]:

                reserve = math.ceil(
                    original_quantity
                    * WAREHOUSE_RESERVE_PERCENTAGE / 100
                )

            else:

                prediction = stockout[
                    (stockout["facility_id"] == facility_id)
                    & (stockout["medicine_id"] == medicine_id)
                ]

                if prediction.empty:
                    continue

                demand = float(
                    prediction.iloc[0]["average_daily_demand"]
                )

                lead_time_row = medicines[
                    medicines["id"] == medicine_id
                ]

                if lead_time_row.empty:
                    continue

                lead_time = float(
                    lead_time_row.iloc[0]["lead_time_days"]
                )

                reserve = math.ceil(
                    demand * (
                        lead_time + DEFAULT_SAFETY_STOCK_DAYS
                    )
                )

            donor_transfer_limits[
                (facility_id, medicine_id)
            ] = max(
                0,
                original_quantity - reserve
            )

    # -------------------------------------------------
    # IDENTIFY SHORTAGE RECIPIENTS
    # -------------------------------------------------

    recipients = stockout[
        stockout["risk_level"].isin(
            ["CRITICAL", "WARNING"]
        )
        & (stockout["average_daily_demand"] > 0)
    ].copy()

    recipients["priority"] = recipients[
        "risk_level"
    ].map({
        "CRITICAL": 1,
        "WARNING": 2
    })

    recipients = recipients.sort_values(
        by=["priority", "days_of_stock"],
        ascending=[True, True]
    )

    proposals = []

    # -------------------------------------------------
    # PROCESS EACH RECIPIENT
    # -------------------------------------------------

    for _, recipient in recipients.iterrows():

        recipient_id = recipient["facility_id"]
        medicine_id = recipient["medicine_id"]

        recipient_facility = facilities[
            facilities["id"] == recipient_id
        ]

        medicine = medicines[
            medicines["id"] == medicine_id
        ]

        if recipient_facility.empty or medicine.empty:
            continue

        recipient_info = recipient_facility.iloc[0]
        medicine_info = medicine.iloc[0]

        recipient_stock = remaining_stock.get(
            (recipient_id, medicine_id),
            0
        )

        daily_demand = float(
            recipient["average_daily_demand"]
        )

        if daily_demand <= 0:
            continue

        # ---------------------------------------------
        # CALCULATE 14-DAY REPLENISHMENT REQUIREMENT
        # ---------------------------------------------

        required_stock = (
            daily_demand * TARGET_REPLENISHMENT_DAYS
        )

        required_quantity = max(
            0,
            math.ceil(required_stock - recipient_stock)
        )

        if required_quantity < MINIMUM_TRANSFER_QUANTITY:
            continue

        # ---------------------------------------------
        # FIND POTENTIAL DONORS
        # ---------------------------------------------

        donors = facilities[
            facilities["id"] != recipient_id
        ].copy()

        donors["warehouse_priority"] = (
            donors["is_warehouse"].astype(int)
        )

        donors = donors.sort_values(
            by="warehouse_priority",
            ascending=False
        )

        for _, donor in donors.iterrows():

            donor_id = donor["id"]

            donor_stock = remaining_stock.get(
                (donor_id, medicine_id),
                0
            )

            if donor_stock < MINIMUM_TRANSFER_QUANTITY:
                continue

            transfer_limit = donor_transfer_limits.get(
                (donor_id, medicine_id),
                0
            )

            if transfer_limit < MINIMUM_TRANSFER_QUANTITY:
                continue

            # -----------------------------------------
            # TRANSPORT FEASIBILITY
            # -----------------------------------------

            distance = calculate_road_distance(
                donor["latitude"],
                donor["longitude"],
                recipient_info["latitude"],
                recipient_info["longitude"]
            )

            travel_time = calculate_travel_time(distance)

            if distance > MAX_TRANSFER_DISTANCE_KM:
                continue

            if travel_time > MAX_TRANSFER_TIME_HOURS:
                continue

            # -----------------------------------------
            # FIND DONOR BATCHES USING FEFO
            # -----------------------------------------

            donor_batches = inventory[
                (inventory["facility_id"] == donor_id)
                & (inventory["medicine_id"] == medicine_id)
            ].copy()

            donor_batches = donor_batches.sort_values(
                by="expiry_date",
                ascending=True
            )

            for _, batch in donor_batches.iterrows():

                # Re-read remaining stock and transferable headroom on each batch
                # so multi-batch allocations cannot bypass the donor's reserve.
                donor_stock = remaining_stock.get(
                    (donor_id, medicine_id),
                    0
                )
                transfer_limit = donor_transfer_limits.get(
                    (donor_id, medicine_id),
                    0
                )

                if (
                    donor_stock < MINIMUM_TRANSFER_QUANTITY
                    or transfer_limit < MINIMUM_TRANSFER_QUANTITY
                ):
                    break

                batch_id = batch["batch_id"]

                available_batch_quantity = (
                    batch_remaining.get(batch_id, 0)
                )

                if available_batch_quantity <= 0:
                    continue

                batch_expiry = batch["expiry_date"].date()

                days_to_expiry = (
                    batch_expiry - today
                ).days

                arrival_date = today + timedelta(
                    days=ESTIMATED_ARRIVAL_DAYS
                )

                shelf_life_on_arrival = (
                    batch_expiry - arrival_date
                ).days

                if (
                    shelf_life_on_arrival
                    < MINIMUM_SHELF_LIFE_ON_ARRIVAL_DAYS
                ):
                    continue

                # -------------------------------------
                # EXPIRY FEASIBILITY
                # -------------------------------------

                expiry_feasible_quantity = (
                    calculate_expiry_feasible_quantity(
                        recipient_stock=recipient_stock,
                        daily_demand=daily_demand,
                        arrival_date=arrival_date,
                        batch_expiry=batch_expiry
                    )
                )

                # -------------------------------------
                # FINAL TRANSFER QUANTITY
                # -------------------------------------

                transfer_quantity = min(
                    required_quantity,
                    transfer_limit,
                    available_batch_quantity,
                    expiry_feasible_quantity
                )

                if (
                    transfer_quantity
                    < MINIMUM_TRANSFER_QUANTITY
                ):
                    continue

                # -------------------------------------
                # CALCULATE POST-TRANSFER STOCK
                # -------------------------------------

                donor_remaining_stock = (
                    donor_stock - transfer_quantity
                )

                recipient_stock_after = (
                    recipient_stock + transfer_quantity
                )

                recipient_days_after = round(
                    recipient_stock_after / daily_demand,
                    2
                )

                # -------------------------------------
                # CREATE TRANSFER PROPOSAL
                # -------------------------------------

                proposal = {

                    "proposal_id": (
                        "TRF-"
                        + uuid.uuid4().hex[:8].upper()
                    ),

                    "donor_facility_id": donor_id,

                    "donor_facility_name": donor["name"],

                    "recipient_facility_id": recipient_id,

                    "recipient_facility_name": (
                        recipient_info["name"]
                    ),

                    "medicine_id": medicine_id,

                    "medicine_name": medicine_info["name"],

                    "batch_id": batch_id,

                    "proposed_quantity": transfer_quantity,

                    "donor_stock_before_transfer": donor_stock,

                    "donor_remaining_stock": (
                        donor_remaining_stock
                    ),

                    "recipient_stock_before_transfer": (
                        recipient_stock
                    ),

                    "recipient_stock_after_transfer": (
                        recipient_stock_after
                    ),

                    "recipient_days_of_stock": round(
                        float(recipient["days_of_stock"]),
                        2
                    ),

                    "recipient_days_after_transfer": (
                        recipient_days_after
                    ),

                    "distance_km": round(distance, 2),

                    "travel_time_hours": round(
                        travel_time, 2
                    ),

                    "arrival_date": arrival_date,

                    "expiry_date": batch_expiry,

                    "days_to_expiry": days_to_expiry,

                    "shelf_life_on_arrival_days": (
                        shelf_life_on_arrival
                    ),

                    "expiry_feasible_quantity": (
                        expiry_feasible_quantity
                    ),

                    "estimated_consumption_before_expiry": (
                        transfer_quantity
                    ),

                    "expiry_feasibility": "FEASIBLE",

                    "reason": (
                        f"{recipient_info['name']} has "
                        f"{recipient['days_of_stock']:.1f} "
                        f"days of stock remaining. "
                        f"The proposed transfer of "
                        f"{transfer_quantity} units provides "
                        f"approximately {recipient_days_after:.1f} "
                        f"days of total stock coverage. "
                        f"The batch is expected to remain usable "
                        f"until {batch_expiry}. "
                        f"{donor['name']} retains its protected "
                        f"stock reserve."
                    ),

                    "generated_date": today,

                    "status": "PENDING_APPROVAL",
                }

                proposals.append(proposal)

                # -------------------------------------
                # UPDATE TEMPORARY PLANNING QUANTITIES
                # -------------------------------------

                remaining_stock[
                    (donor_id, medicine_id)
                ] -= transfer_quantity

                remaining_stock[
                    (recipient_id, medicine_id)
                ] += transfer_quantity

                donor_transfer_limits[
                    (donor_id, medicine_id)
                ] -= transfer_quantity

                batch_remaining[batch_id] -= transfer_quantity

                # Update recipient stock for subsequent
                # donor/batch calculations.
                recipient_stock += transfer_quantity

                required_quantity -= transfer_quantity

                if (
                    required_quantity
                    < MINIMUM_TRANSFER_QUANTITY
                ):
                    break

            if (
                required_quantity
                < MINIMUM_TRANSFER_QUANTITY
            ):
                break

    # =================================================
    # SAVE PROPOSALS
    # =================================================

    output = pd.DataFrame(proposals)

    output_path = DATA_DIR / "transfer_proposals.csv"

    output.to_csv(output_path, index=False)

    # =================================================
    # DISPLAY RESULTS
    # =================================================

    print("\n========================================")
    print("          MEDIRAKSHA AI")
    print("      SMART REDISTRIBUTION ENGINE")
    print("========================================")

    print(
        f"\nReplenishment target: "
        f"{TARGET_REPLENISHMENT_DAYS} days"
    )

    print(
        f"Warehouse reserve: "
        f"{WAREHOUSE_RESERVE_PERCENTAGE}%"
    )

    print(
        f"Maximum transfer distance: "
        f"{MAX_TRANSFER_DISTANCE_KM} km"
    )

    print(
        f"Maximum transport time: "
        f"{MAX_TRANSFER_TIME_HOURS} hours"
    )

    print(
        f"\nTotal transfer proposals: {len(output)}"
    )

    if not output.empty:

        print("\nTRANSFER PROPOSALS\n")

        columns = [
            "donor_facility_name",
            "recipient_facility_name",
            "medicine_name",
            "batch_id",
            "proposed_quantity",
            "distance_km",
            "travel_time_hours",
            "expiry_feasibility",
            "status"
        ]

        print(
            output[columns].to_string(index=False)
        )

        print("\nStatus summary:")

        print(
            output["status"].value_counts().to_string()
        )

        print("\nExpiry feasibility summary:")

        print(
            output["expiry_feasibility"]
            .value_counts()
            .to_string()
        )

    else:

        print(
            "\nNo feasible transfer proposals found."
        )

    print(
        f"\nSaved to: {output_path}"
    )

    print("\n========================================")

    return output


# =====================================================
# RUN ENGINE
# =====================================================

if __name__ == "__main__":

    generate_transfer_proposals()