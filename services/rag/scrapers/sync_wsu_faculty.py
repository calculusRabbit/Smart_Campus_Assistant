"""Preview synchronization of WSU School of Computing faculty with PostgreSQL."""

from database import get_connection
from services.rag.scrapers.scrape_wsu_faculty import fetch_faculty

SCHOOL_NAME = "College of Engineering"
DEPARTMENT_NAME = "School of Computing"
DEPARTMENT_CODE = "SOC"

DEPARTMENT_CODES = {
    "School of Computing": "SOC",
    "Electrical and Computer Engineering": "ECE",
    "Mechanical Engineering": "ME",
    "Aerospace Engineering": "AE",
    "Biomedical Engineering": "BME",
}



def normalize_faculty_name(full_name: str) -> tuple[str, str]:
    """Remove known academic titles and split a faculty display name."""
    import re

    name = " ".join(full_name.strip().split())

    # Remove an academic title at the beginning.
    name = re.sub(r"^Dr\.?\s+", "", name, flags=re.IGNORECASE)

    # Remove recognized credentials at the end, including combinations.
    credential_pattern = (
        r"\s*,?\s*(?:Ph\.?D\.?|F\.\s*ASME|MS)\.?,?\s*$"
    )

    while True:
        cleaned = re.sub(
            credential_pattern,
            "",
            name,
            flags=re.IGNORECASE,
        ).strip()

        if cleaned == name:
            break

        name = cleaned

    parts = name.split(maxsplit=1)

    if len(parts) != 2:
        raise ValueError(f"Invalid faculty name: {full_name}")

    return parts[0], parts[1]


def preview_sync() -> None:
    faculty = fetch_faculty()

    if not faculty:
        raise RuntimeError("No faculty records extracted; synchronization aborted.")

    emails = [person["email"] for person in faculty]

    if len(emails) != len(set(emails)):
        raise ValueError("Duplicate faculty emails detected.")

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT school_id FROM schools WHERE school_name = %s",
                (SCHOOL_NAME,),
            )
            school = cursor.fetchone()

            department = None

            if school:
                cursor.execute(
                    """
                    SELECT department_id
                    FROM departments
                    WHERE school_id = %s AND department_name = %s
                    """,
                    (school["school_id"], DEPARTMENT_NAME),
                )
                department = cursor.fetchone()

            cursor.execute(
                """
                SELECT instructor_id, instructor_email
                FROM instructors
                WHERE instructor_email = ANY(%s)
                """,
                (emails,),
            )

            existing = {
                row["instructor_email"].lower(): row["instructor_id"]
                for row in cursor.fetchall()
            }

    print("\n=== WSU FACULTY SYNCHRONIZATION DRY RUN ===")
    print("Faculty records:", len(faculty))

    print("\nSchool:")
    print(
        "EXISTS" if school else "WOULD CREATE",
        SCHOOL_NAME,
    )

    print("\nDepartment:")
    print(
        "EXISTS" if department else "WOULD CREATE",
        DEPARTMENT_NAME,
    )

    print("\nFaculty:")
    for person in faculty:
        email = person["email"]

        if email in existing:
            status = f"EXISTS (ID {existing[email]})"
        else:
            status = "WOULD INSERT"

        print(f"{status}: {person['name']} <{email}>")

    print("\nNo database changes were made.")


def validate_faculty(faculty: list[dict[str, str]]) -> None:
    """Validate faculty records before database operations."""
    if not faculty:
        raise ValueError("Cannot synchronize an empty faculty list.")

    emails = [person["email"].strip().lower() for person in faculty]

    if len(emails) != len(set(emails)):
        raise ValueError("Duplicate faculty emails detected.")

    for person in faculty:
        name = person["name"].strip()
        email = person["email"].strip().lower()
        first_name, last_name = normalize_faculty_name(name)

        if len(first_name) >= 30 or len(last_name) >= 50:
            raise ValueError(f"Faculty name exceeds database limits: {name}")

        if not email.endswith("@wichita.edu") or " " in email:
            raise ValueError(f"Invalid WSU faculty email: {email}")


def apply_sync(
    faculty: list[dict[str, str]],
    commit: bool = False,
) -> dict[str, int | bool]:
    """Synchronize verified faculty using a single database transaction."""
    validate_faculty(faculty)

    departments = list(dict.fromkeys(
        person.get("department", DEPARTMENT_NAME)
        for person in faculty
    ))

    for department_name in departments:
        if department_name not in DEPARTMENT_CODES:
            raise ValueError(f"Unsupported WSU department: {department_name}")

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO schools (school_name)
                VALUES (%s)
                ON CONFLICT (school_name)
                DO UPDATE SET school_name = EXCLUDED.school_name
                RETURNING school_id
                """,
                (SCHOOL_NAME,),
            )
            school = cursor.fetchone()
            if school is None:
                raise RuntimeError("School synchronization returned no record")
            school_id = school["school_id"]

            department_ids = {}

            for department_name in departments:
                department_code = DEPARTMENT_CODES[department_name]

                cursor.execute(
                    """
                    INSERT INTO departments (
                        school_id, department_name, department_code
                    )
                    VALUES (%s, %s, %s)
                    ON CONFLICT (school_id, department_name)
                    DO UPDATE SET department_name = EXCLUDED.department_name
                    RETURNING department_id
                    """,
                    (school_id, department_name, department_code),
                )

                department = cursor.fetchone()
                if department is None:
                    raise RuntimeError("Department synchronization returned no record")
                department_ids[department_name] = department["department_id"]

            inserted = 0
            existing = 0

            for person in faculty:
                first_name, last_name = normalize_faculty_name(
                    person["name"]
                )
                department_id = department_ids[
                    person.get("department", DEPARTMENT_NAME)
                ]
                email = person["email"].strip().lower()

                cursor.execute(
                    """
                    INSERT INTO instructors (
                        instructor_fname,
                        instructor_lnames,
                        instructor_department,
                        instructor_email
                    )
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (instructor_email) DO NOTHING
                    RETURNING instructor_id
                    """,
                    (first_name, last_name, department_id, email),
                )

                if cursor.fetchone():
                    inserted += 1
                else:
                    existing += 1

            if not commit:
                connection.rollback()

    return {
        "faculty_total": len(faculty),
        "inserted": inserted,
        "already_existing": existing,
        "committed": commit,
    }


if __name__ == "__main__":
    preview_sync()
