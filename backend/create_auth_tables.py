from app.database import engine, Base
from app.models.models import User, PasswordResetToken


def create_auth_tables():
    try:
        Base.metadata.create_all(
            bind=engine,
            tables=[
                User.__table__,
                PasswordResetToken.__table__
            ]
        )

        print("\nAuthentication tables created successfully!")

        print("\nNew tables:")
        print("- users")
        print("- password_reset_tokens")

        print("\nExisting database tables have been preserved.")

    except Exception as error:
        print("\nError creating authentication tables:")
        print(str(error))


if __name__ == "__main__":
    create_auth_tables()