import csv
from pathlib import Path
from decimal import Decimal, InvalidOperation

import pandas as pd

from sqlalchemy import MetaData, select, func
from sqlalchemy.sql.sqltypes import (
    Boolean,
    Date,
    DateTime,
    Integer,
    BigInteger,
    SmallInteger,
    Float,
    Numeric
)

from app.database import engine


# --------------------------------------------------
# PATH CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "app" / "data"


# --------------------------------------------------
# CSV FILES AND DATABASE TABLES
# --------------------------------------------------

MIGRATION_FILES = [
    ("facilities.csv", "facilities"),
    ("medicines.csv", "medicines"),
    ("consumption_history.csv", "consumption_history"),
    ("inventory_batches.csv", "inventory_batches"),
    ("stockout_predictions.csv", "stockout_predictions"),
    ("expiry_intelligence.csv", "expiry_intelligence"),
    ("transfer_proposals.csv", "transfer_proposals"),
    ("procurement_recommendations.csv", "procurement_recommendations"),
    ("demand_forecasts.csv", "demand_forecasts"),
]


# --------------------------------------------------
# DATA TYPE CONVERSION
# --------------------------------------------------

def convert_value(value, column):
    """
    Convert CSV values into PostgreSQL-compatible Python values.
    Handles empty strings, NULL values, dates and numeric fields.
    """

    # Handle missing values
    if value is None:
        return None

    if isinstance(value, str):
        value = value.strip()

        if value == "":
            return None

    if pd.isna(value):
        return None

    column_type = column.type

    # Boolean conversion
    if isinstance(column_type, Boolean):

        if isinstance(value, bool):
            return value

        return str(value).strip().lower() in (
            "true", "1", "yes", "y"
        )

    # DateTime conversion
    if isinstance(column_type, DateTime):
        return pd.to_datetime(value).to_pydatetime()

    # Date conversion
    if isinstance(column_type, Date):
        return pd.to_datetime(value).date()

    # Integer conversion
    if isinstance(
        column_type,
        (Integer, BigInteger, SmallInteger)
    ):
        return int(float(value))

    # Floating-point conversion
    if isinstance(column_type, Float):
        return float(value)

    # Decimal / Numeric conversion
    if isinstance(column_type, Numeric):
        try:
            return Decimal(str(value))
        except InvalidOperation:
            raise ValueError(
                f"Invalid numeric value '{value}' "
                f"for column '{column.name}'"
            )

    # String and other values
    return value


# --------------------------------------------------
# DATABASE MIGRATION
# --------------------------------------------------

def migrate():

    metadata = MetaData()

    # Read existing PostgreSQL table definitions
    metadata.reflect(bind=engine)

    print("\nStarting MediRaksha AI database migration...\n")

    total_records = 0

    # A single transaction protects the entire migration.
    # If an error occurs, all inserts are rolled back.
    with engine.begin() as connection:

        # ------------------------------------------
        # CHECK TABLES BEFORE IMPORTING
        # ------------------------------------------

        print("Checking database tables...\n")

        for _, table_name in MIGRATION_FILES:

            table = metadata.tables.get(table_name)

            if table is None:
                raise Exception(
                    f"Database table not found: {table_name}"
                )

            existing_count = connection.execute(
                select(func.count()).select_from(table)
            ).scalar_one()

            if existing_count > 0:
                raise Exception(
                    f"{table_name} already contains "
                    f"{existing_count} records. "
                    "Migration stopped to prevent duplicates."
                )

        print("All destination tables are empty.\n")

        # ------------------------------------------
        # IMPORT CSV DATA
        # ------------------------------------------

        for filename, table_name in MIGRATION_FILES:

            file_path = DATA_DIR / filename

            if not file_path.exists():
                raise FileNotFoundError(
                    f"CSV file not found: {file_path}"
                )

            table = metadata.tables[table_name]

            print(
                f"Importing {filename} -> {table_name}"
            )

            rows = []

            # Read CSV
            with open(
                file_path,
                "r",
                newline="",
                encoding="utf-8-sig"
            ) as file:

                reader = csv.DictReader(file)

                csv_columns = set(reader.fieldnames or [])

                database_columns = set(table.columns.keys())

                # Check for missing database columns
                missing_columns = (
                    csv_columns - database_columns
                )

                if missing_columns:
                    raise Exception(
                        f"Missing database columns in "
                        f"{table_name}: {missing_columns}"
                    )

                # Convert each CSV record
                for row_number, csv_row in enumerate(
                    reader,
                    start=2
                ):

                    row = {}

                    for column_name, value in csv_row.items():

                        if column_name not in table.columns:
                            continue

                        column = table.columns[column_name]

                        try:
                            row[column_name] = convert_value(
                                value,
                                column
                            )

                        except Exception as error:
                            raise ValueError(
                                f"Error in {filename}, "
                                f"row {row_number}, "
                                f"column {column_name}: {error}"
                            )

                    rows.append(row)

            # Insert records
            if rows:

                connection.execute(
                    table.insert(),
                    rows
                )

            imported_count = len(rows)

            total_records += imported_count

            print(
                f"  Successfully imported: "
                f"{imported_count} records\n"
            )

        # ------------------------------------------
        # VERIFY IMPORTED RECORD COUNTS
        # ------------------------------------------

        print("Verifying imported records...\n")

        for _, table_name in MIGRATION_FILES:

            table = metadata.tables[table_name]

            count = connection.execute(
                select(func.count()).select_from(table)
            ).scalar_one()

            print(
                f"{table_name}: {count} records"
            )

    # ----------------------------------------------
    # MIGRATION SUCCESS
    # ----------------------------------------------

    print("\n" + "=" * 55)

    print("MEDIRAKSHA AI DATABASE MIGRATION COMPLETED!")

    print(f"Total records imported: {total_records}")

    print("=" * 55)


# --------------------------------------------------
# MAIN EXECUTION
# --------------------------------------------------

if __name__ == "__main__":

    try:

        migrate()

    except Exception as error:

        print("\nMIGRATION FAILED!")

        print(f"Reason: {error}")

        print(
            "\nAny inserts in the failed transaction "
            "have been rolled back."
        )

        raise