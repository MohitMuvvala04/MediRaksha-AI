from sqlalchemy import text
from app.database import engine


ALTER_COMMANDS = [
    """
    ALTER TABLE procurement_recommendations
    ADD COLUMN IF NOT EXISTS facility_name VARCHAR(200)
    """,
    """
    ALTER TABLE procurement_recommendations
    ADD COLUMN IF NOT EXISTS medicine_name VARCHAR(200)
    """,
    """
    ALTER TABLE procurement_recommendations
    ADD COLUMN IF NOT EXISTS safety_stock_days INTEGER
    """,
    """
    ALTER TABLE procurement_recommendations
    ADD COLUMN IF NOT EXISTS review_period_days INTEGER
    """,
    """
    ALTER TABLE procurement_recommendations
    ADD COLUMN IF NOT EXISTS approved_incoming_transfers DOUBLE PRECISION
    """,
    """
    ALTER TABLE procurement_recommendations
    ADD COLUMN IF NOT EXISTS approved_outgoing_transfers DOUBLE PRECISION
    """
]


def fix_schema():

    print("\nFixing procurement_recommendations table...\n")

    with engine.begin() as connection:

        for command in ALTER_COMMANDS:
            connection.execute(text(command))

    print("Procurement schema updated successfully!")

    with engine.connect() as connection:

        result = connection.execute(text("""
            SELECT column_name, data_type
            FROM information_schema.columns
            WHERE table_name = 'procurement_recommendations'
            ORDER BY ordinal_position
        """))

        print("\nUpdated columns:")

        for row in result:
            print(f"{row.column_name}: {row.data_type}")


if __name__ == "__main__":
    fix_schema()