from sqlalchemy import text
from app.database import engine


ALTER_COMMANDS = [
    """
    ALTER TABLE demand_forecasts
    ADD COLUMN IF NOT EXISTS forecast_horizon_day INTEGER
    """,
    """
    ALTER TABLE demand_forecasts
    ADD COLUMN IF NOT EXISTS data_type VARCHAR(50)
    """
]


def fix_schema():

    print("\nFixing demand_forecasts table...\n")

    with engine.begin() as connection:

        for command in ALTER_COMMANDS:
            connection.execute(text(command))

    print("Forecast schema updated successfully!")

    with engine.connect() as connection:

        result = connection.execute(text("""
            SELECT column_name, data_type
            FROM information_schema.columns
            WHERE table_name = 'demand_forecasts'
            ORDER BY ordinal_position
        """))

        print("\nUpdated columns:")

        for row in result:
            print(f"{row.column_name}: {row.data_type}")


if __name__ == "__main__":
    fix_schema()