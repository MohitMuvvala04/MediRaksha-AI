from app.database import SessionLocal
from app.services.inventory_refresh import refresh_inventory_intelligence


def main():
    db = SessionLocal()

    try:
        print("\nStarting inventory intelligence refresh...\n")

        result = refresh_inventory_intelligence(db)

        db.commit()

        print("REFRESH COMPLETED SUCCESSFULLY!")
        print("--------------------------------")

        print(result)

        print("\nStockout predictions refreshed.")
        print("Expiry intelligence refreshed.")
        print("Procurement recommendations refreshed.")

    except Exception as error:
        db.rollback()

        print("\nINVENTORY REFRESH FAILED!")
        print("--------------------------------")
        print(str(error))

    finally:
        db.close()


if __name__ == "__main__":
    main()