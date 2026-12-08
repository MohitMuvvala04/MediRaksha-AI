"""Non-destructive helper to ensure all model indexes exist on an existing PostgreSQL database."""

from app.database import Base, engine
from app.models import models  # noqa: F401


def create_missing_indexes() -> int:
    created = 0
    for table in Base.metadata.tables.values():
        for index in table.indexes:
            index.create(bind=engine, checkfirst=True)
            created += 1
    return created


if __name__ == "__main__":
    count = create_missing_indexes()
    print(f"Verified/created {count} indexes across {len(Base.metadata.tables)} tables.")
