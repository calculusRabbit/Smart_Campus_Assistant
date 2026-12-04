# create a new admin account.
# run inside the backend container:
#    docker compose exec backend python -m scripts.create_admin reviewer_1


import getpass
import sys

from psycopg.errors import UniqueViolation

from auth import hash_password
from database import get_connection
from services.username_policy import weak_password_reason


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("usage: python -m scripts.create_admin USERNAME")

    username = sys.argv[1]

    if not 5 <= len(username) <= 30:
        sys.exit("The username must be 5 to 30 characters")

    password = getpass.getpass("Password (at least 14 characters): ")

    if len(password) < 14:
        sys.exit("Use at least 14 characters for an administrator password")

    if password != getpass.getpass("Repeat password: "):
        sys.exit("The passwords differ")

    reason = weak_password_reason(password)

    if reason:
        sys.exit(reason)

    try:
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO Users (username, account_type, hashed_password) "
                "VALUES (%s, 'admin', %s)",
                (username, hash_password(password)),
            )
    except UniqueViolation:
        sys.exit("That username is already taken")

    print(f"Administrator {username} created")


if __name__ == "__main__":
    main()
