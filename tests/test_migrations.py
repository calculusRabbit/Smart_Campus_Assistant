import os
from pathlib import Path

import psycopg

MIGRATIONS = Path(__file__).parent.parent / "migrations"

# a new empty database, so the real data is never touched
TEST_DATABASE = "migration_test"


def connect(dbname):
    return psycopg.connect(
        dbname=dbname,
        user=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD"),
        host=os.getenv("POSTGRES_HOST"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        autocommit=True,
    )


# runs the sql files one after another (some files start with a BOM, utf-8-sig skips it)
def run_files(connection, names):
    for name in names:
        connection.execute((MIGRATIONS / name).read_text(encoding="utf-8-sig"))


def count_tables(connection):
    row = connection.execute(
        "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'"
    ).fetchone()
    return row[0]


def test_every_migration_has_a_down_script():
    for up in MIGRATIONS.glob("*_UP.sql"):
        down = up.name.replace("_UP.sql", "_DOWN.sql")
        assert (MIGRATIONS / down).exists(), down + " is missing"


def test_migrations_go_up_down_and_up_again():
    ups = sorted(path.name for path in MIGRATIONS.glob("*_UP.sql"))
    # going down starts with the newest one
    downs = [name.replace("_UP.sql", "_DOWN.sql") for name in reversed(ups)]

    admin = connect("postgres")
    admin.execute(f"DROP DATABASE IF EXISTS {TEST_DATABASE} WITH (FORCE)")
    admin.execute(f"CREATE DATABASE {TEST_DATABASE}")

    try:
        test_db = connect(TEST_DATABASE)

        run_files(test_db, ups)
        assert count_tables(test_db) > 0

        run_files(test_db, downs)
        assert count_tables(test_db) == 0

        # the scripts can be run again after a rollback
        run_files(test_db, ups)
        assert count_tables(test_db) > 0

        test_db.close()
    finally:
        admin.execute(f"DROP DATABASE IF EXISTS {TEST_DATABASE} WITH (FORCE)")
        admin.close()
