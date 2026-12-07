from sqlalchemy import text
from app.database import engine

try:
    with engine.connect() as connection:
        result = connection.execute(text("SELECT version();"))

        print("\nPostgreSQL connection successful!")
        print("\nDatabase server:")
        print(result.fetchone()[0])
        print("\nMediRaksha AI database is ready!")

except Exception as error:
    print("\nDatabase connection failed!")
    print(error)