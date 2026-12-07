"""Populate a development database with official WSU academic data."""

import argparse
import os

from database import get_connection
from services.rag.scrapers import sync_wsu_courses as courses
from services.rag.scrapers import sync_wsu_faculty as faculty
from services.rag.scrapers.scrape_wsu_faculty import fetch_faculty


def verify_database(expected_database: str) -> None:
    """Prevent accidental imports into an unintended database."""
    if os.environ.get("APP_ENV") not in {"development", "test"}:
        raise RuntimeError("Development or test environment required.")

    with get_connection() as conn:
        row = conn.execute("SELECT current_database() AS db").fetchone()

        if row is None or row["db"] != expected_database:
            raise RuntimeError("Unexpected database.")

        print("Connected database:", row["db"], flush=True)


def ensure_departments() -> None:
    """Create missing WSU engineering departments."""
    with get_connection() as conn:
        school = conn.execute(
            "SELECT school_id FROM schools WHERE school_name = %s",
            (faculty.SCHOOL_NAME,),
        ).fetchone()

        if school is None:
            raise RuntimeError("WSU school not found.")

        for name, code in faculty.DEPARTMENT_CODES.items():
            conn.execute(
                """
                INSERT INTO departments (
                    school_id, department_name, department_code
                )
                VALUES (%s, %s, %s)
                ON CONFLICT (school_id, department_name)
                DO NOTHING
                """,
                (school["school_id"], name, code),
            )


def verify_department_scope() -> None:
    """Reject ambiguous department mappings before course imports."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT d.department_name, s.school_name
            FROM departments d
            JOIN schools s ON s.school_id = d.school_id
            WHERE d.department_name = ANY(%s)
            """,
            (list(faculty.DEPARTMENT_CODES),),
        ).fetchall()

        if any(row["school_name"] != faculty.SCHOOL_NAME for row in rows):
            raise RuntimeError("Ambiguous department mappings detected.")


def main() -> None:
    """Fetch, validate and optionally import WSU academic records."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    verify_database(args.database)
    verify_department_scope()

    print("\nFetching official WSU courses...", flush=True)

    course_records = courses.fetch_eligible_courses()
    courses.validate_courses(course_records)

    print("Eligible courses:", len(course_records), flush=True)

    faculty_records = []
    seen_emails: set[str] = set()

    for department in faculty.DEPARTMENT_CODES:
        print("Fetching faculty:", department, flush=True)

        records = fetch_faculty(department)

        if not records:
            raise RuntimeError(f"No faculty found for {department}")

        for person in records:
            email = person["email"].strip().lower()

            if email not in seen_emails:
                faculty_records.append(person)
                seen_emails.add(email)

    faculty.validate_faculty(faculty_records)

    print("Unique faculty:", len(faculty_records), flush=True)

    if not args.apply:
        print("Preview only. No records imported.")
        return

    print("\nImporting faculty...", flush=True)
    print(faculty.apply_sync(faculty_records, commit=True))

    ensure_departments()
    verify_department_scope()

    print("\nImporting courses...", flush=True)
    print(courses.apply_sync(course_records, commit=True))

    print("\nWSU academic data bootstrap completed.")


if __name__ == "__main__":
    main()
