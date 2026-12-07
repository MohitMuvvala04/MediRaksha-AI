from sqlalchemy import text
from app.database import engine

ALTER_COMMANDS = [
    """
    ALTER TABLE expiry_intelligence
    ADD COLUMN IF NOT EXISTS current_quantity INTEGER
    """,
    """
    ALTER TABLE expiry_intelligence
    ADD COLUMN IF NOT EXISTS daily_demand DOUBLE PRECISION
    """,
    """
    ALTER TABLE expiry_intelligence
    ADD COLUMN IF NOT EXISTS expiry_date DATE
    """,
    """
    ALTER TABLE expiry_intelligence
    ADD COLUMN IF NOT EXISTS days_to_expiry INTEGER
    """,
    """
    ALTER TABLE expiry_intelligence
    ADD COLUMN IF NOT EXISTS recommendation VARCHAR(100)
    """
]

def fix_schema():
    print("\nFixing expiry_intelligence table...\n")

    with engine.begin() as connection:
        for command in ALTER_COMMANDS:
            connection.execute(text(command))

    print("Expiry intelligence schema updated successfully!")

    with engine.connect() as connection:
        result = connection.execute(text("""
            SELECT column_name, data_type
            FROM information_schema.columns
            WHERE table_name = 'expiry_intelligence'
            ORDER BY ordinal_position
        """))

        print("\nUpdated columns:")

        for row in result:
            print(f"{row.column_name}: {row.data_type}")


if __name__ == "__main__":
    fix_schema()