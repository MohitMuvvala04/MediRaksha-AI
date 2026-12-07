from app.database import Base, engine
from app.models import models

def create_tables():
    try:
        print("\nCreating MediRaksha AI database tables...")

        Base.metadata.create_all(bind=engine)

        print("\nAll database tables created successfully!")

        print("\nTables created:")

        for table_name in Base.metadata.tables:
            print(f"  - {table_name}")

        print(f"\nTotal tables: {len(Base.metadata.tables)}")

    except Exception as error:
        print("\nTable creation failed!")
        print(error)


if __name__ == "__main__":
    create_tables()