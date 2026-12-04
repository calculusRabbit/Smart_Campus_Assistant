"""Review queries: local reviews, live RateMyProfessors reviews, posting and voting."""

from datetime import UTC, datetime
from typing import Any

import psycopg
from fastapi import HTTPException
from psycopg import Connection

from services import review_filters as rf
from services import rmp
from services.review_models import NewReview

Conn = Connection[dict[str, Any]]
Row = dict[str, Any]

LOCAL_SQL = """
SELECT rg.review_id, rg.rating, rg.review_title, rg.review_comment, rg.review_tags,
       rg.submitted, rg.upvote_count, rg.downvote_count,
       CASE WHEN rg.anonymous THEN rg.anonymous_username ELSE s.first_name END AS author,
       (rg.student_id = %(sid)s) AS mine,
       (SELECT v.is_upvote FROM Review_votes v
         WHERE v.review_id = rg.review_id AND v.voter_id = %(sid)s) AS my_vote,
       re.offering_id, re.instructor_id, re.class_method, re.student_tips,
       o.course_id, c.course_code || ' ' || c.course_number AS course_code,
       i.instructor_fname || ' ' || i.instructor_lnames AS instructor_name,
       rd.dining_id, dn.dining_name, rd.ordered_items, rd.order_method,
       rd.cleanliness_rating, rd.service_rating, rd.spiciness_rating,
       rd.recommended_food, rd.avoid_food, rd.accommodates_diets, rd.drive_through,
       rd.quick_service, rd.recommend_couples, rd.recommend_groups,
       rr.resource_type, rr.campus_staff,
       CASE WHEN re.review_id IS NOT NULL THEN 'educational'
            WHEN rd.review_id IS NOT NULL THEN 'dining'
            WHEN rr.review_id IS NOT NULL THEN 'resource'
            ELSE 'generic' END AS kind
FROM Reviews_generic rg
JOIN Students s ON s.student_id = rg.student_id
LEFT JOIN Reviews_educational re ON re.review_id = rg.review_id
LEFT JOIN Offerings o ON o.offering_id = re.offering_id
LEFT JOIN Courses c ON c.course_id = o.course_id
LEFT JOIN Instructors i ON i.instructor_id = re.instructor_id
LEFT JOIN Reviews_dining rd ON rd.review_id = rg.review_id
LEFT JOIN Dining dn ON dn.dining_id = rd.dining_id
LEFT JOIN Reviews_resources rr ON rr.review_id = rg.review_id
WHERE rg.deleted_timestamp IS NULL
  AND rg.school_id = %(school)s
  AND (%(iid)s::int IS NULL OR re.instructor_id = %(iid)s)
  AND (%(cid)s::int IS NULL OR o.course_id = %(cid)s)
  AND (%(did)s::int IS NULL OR rd.dining_id = %(did)s)
  AND (%(rtype)s::text IS NULL OR rr.resource_type = %(rtype)s)
"""

DINING_KEYS = (
    "ordered_items",
    "order_method",
    "recommended_food",
    "avoid_food",
    "accommodates_diets",
    "drive_through",
    "quick_service",
    "recommend_couples",
    "recommend_groups",
)
DINING_RATINGS = ("cleanliness_rating", "service_rating", "spiciness_rating")


def _one(conn: Conn, sql: str, params: Any = None) -> Row:
    row = conn.execute(sql, params).fetchone()
    if row is None:
        raise RuntimeError("query returned no row")
    return row


def student_school(conn: Conn, student_id: int) -> int | None:
    row = conn.execute(
        "SELECT school_id FROM Enrolments WHERE student_id = %s AND is_primary", (student_id,)
    ).fetchone()
    return row["school_id"] if row else None


def semester_cutoff(conn: Conn, school_id: int) -> datetime | None:
    """Start of the previous session: the 'current and last semester' window starts here."""
    rows = conn.execute(
        "SELECT session_start FROM Sessions WHERE school_id = %s "
        "AND session_start <= CURRENT_DATE ORDER BY session_start DESC LIMIT 2",
        (school_id,),
    ).fetchall()
    if not rows:
        return None
    start = rows[-1]["session_start"]
    return datetime(start.year, start.month, start.day, tzinfo=UTC)


def _float(value: Any) -> float | None:
    return float(value) if value is not None else None


def _details(row: Row) -> Row:
    if row["kind"] == "educational":
        return {"class_method": row["class_method"], "student_tips": row["student_tips"]}
    if row["kind"] == "dining":
        details = {key: row[key] for key in DINING_KEYS}
        details.update({key: _float(row[key]) for key in DINING_RATINGS})
        return details
    if row["kind"] == "resource":
        return {"campus_staff": row["campus_staff"]}
    return {}


def _vote_value(my_vote: bool | None) -> int:
    if my_vote is None:
        return 0
    return 1 if my_vote else -1


def _local_row(row: Row) -> Row:
    up, down = row["upvote_count"], row["downvote_count"]
    return rf.finish(
        {
            "source": "local",
            "id": f"L{row['review_id']}",
            "review_id": row["review_id"],
            "kind": row["kind"],
            "rating": float(row["rating"]),
            "title": row["review_title"],
            "comment": row["review_comment"],
            "tags": list(row["review_tags"] or []),
            "submitted": row["submitted"],
            "up": up,
            "down": down,
            "net": up - down,
            "author": row["author"],
            "mine": row["mine"],
            "my_vote": _vote_value(row["my_vote"]),
            "instructor_id": row["instructor_id"],
            "instructor_name": row["instructor_name"],
            "course_id": row["course_id"],
            "course_code": row["course_code"],
            "offering_id": row["offering_id"],
            "dining_id": row["dining_id"],
            "dining_name": row["dining_name"],
            "resource_type": row["resource_type"],
            "details": _details(row),
        }
    )


def load_local(conn: Conn, school_id: int, student_id: int, f: rf.Filters) -> list[Row]:
    params = {
        "sid": student_id,
        "school": school_id,
        "iid": f.instructor_id,
        "cid": f.course_id,
        "did": f.dining_id,
        "rtype": f.resource_type,
    }
    return [_local_row(row) for row in conn.execute(LOCAL_SQL, params).fetchall()]


def _rmp_instructor_ids(conn: Conn, school_id: int, f: rf.Filters) -> list[int]:
    if f.instructor_id is not None:
        return [f.instructor_id]
    if f.course_id is not None:
        rows = conn.execute(
            "SELECT DISTINCT primary_instructor AS iid FROM Offerings WHERE course_id = %s "
            "AND school_id = %s AND primary_instructor IS NOT NULL",
            (f.course_id, school_id),
        ).fetchall()
    else:  # unscoped search: only instructors that already have local reviews, capped
        rows = conn.execute(
            "SELECT re.instructor_id AS iid FROM Reviews_educational re "
            "JOIN Reviews_generic rg ON rg.review_id = re.review_id "
            "WHERE rg.school_id = %s AND re.instructor_id IS NOT NULL "
            "GROUP BY re.instructor_id ORDER BY COUNT(*) DESC LIMIT %s",
            (school_id, rmp.MAX_FANOUT),
        ).fetchall()
    return [row["iid"] for row in rows]


def _course_key(conn: Conn, course_id: int | None) -> str | None:
    if course_id is None:
        return None
    row = conn.execute(
        "SELECT UPPER(course_code || course_number) AS code FROM Courses WHERE course_id = %s",
        (course_id,),
    ).fetchone()
    return row["code"].replace(" ", "") if row else ""


def _rmp_row(instructor_id: int, name: str, n: int, item: Row) -> Row:
    return rf.finish(
        {
            "source": "rmp",
            "id": f"R{instructor_id}-{n}",
            "review_id": None,
            "kind": "educational",
            "rating": item["rating"],
            "title": f"{item['course_code'] or 'Course'} (RateMyProfessors)",
            "comment": item["comment"],
            "tags": item["tags"],
            "submitted": item["submitted"],
            "up": None,
            "down": None,
            "net": item["net_votes"],
            "author": "RateMyProfessors student",
            "mine": False,
            "my_vote": 0,
            "instructor_id": instructor_id,
            "instructor_name": name,
            "course_id": None,
            "course_code": item["course_code"],
            "offering_id": None,
            "dining_id": None,
            "dining_name": None,
            "resource_type": None,
            "details": {"difficulty": item["difficulty"]},
        }
    )


def _rmp_people(conn: Conn, school_id: int, ids: list[int]) -> list[Row]:
    return conn.execute(
        "SELECT i.instructor_id, s.school_name, "
        "i.instructor_fname || ' ' || i.instructor_lnames AS name "
        "FROM Instructors i JOIN Departments d ON d.department_id = i.instructor_department "
        "JOIN Schools s ON s.school_id = d.school_id "
        "WHERE i.instructor_id = ANY(%s) AND d.school_id = %s",
        (ids, school_id),
    ).fetchall()


def _same_course(item: Row, code: str | None) -> bool:
    return code is None or (item["course_code"] or "").upper().replace(" ", "") == code


def load_rmp(conn: Conn, school_id: int, f: rf.Filters) -> tuple[list[Row], list[str]]:
    """Live RateMyProfessors reviews for the instructors the scope points at."""
    if f.kind in ("dining", "resource") or f.dining_id or f.resource_type or f.offering_id:
        return [], []
    code = _course_key(conn, f.course_id)
    ids = _rmp_instructor_ids(conn, school_id, f)
    if not ids or code == "":
        return [], []
    people = _rmp_people(conn, school_id, ids)
    targets = [(p["instructor_id"], p["school_name"], p["name"]) for p in people]
    results, errors = rmp.fetch_many(targets)
    names = {p["instructor_id"]: p["name"] for p in people}
    rows = [
        _rmp_row(iid, names[iid], n, item)
        for iid, items in results.items()
        for n, item in enumerate(items)
        if _same_course(item, code)
    ]
    return rows, errors


def _page(rows: list[Row], f: rf.Filters, opt: rf.Options, limit: int, offset: int) -> Row:
    window = slice(offset, offset + limit)
    if opt.mix_rmp:
        ordered = rf.sort_rows(rows, f.sort, f.order)
        return {
            "mixed": True,
            "total": len(ordered),
            "reviews": rf.public(ordered[window]),
            "rmp_reviews": [],
        }
    local = rf.sort_rows([row for row in rows if row["source"] == "local"], f.sort, f.order)
    other = rf.sort_rows([row for row in rows if row["source"] == "rmp"], f.sort, f.order)
    return {
        "mixed": False,
        "total": len(local),
        "rmp_total": len(other),
        "reviews": rf.public(local[window]),
        "rmp_reviews": rf.public(other[window]),
    }


def run_search(
    conn: Conn,
    school_id: int,
    student_id: int,
    f: rf.Filters,
    opt: rf.Options,
    limit: int,
    offset: int,
) -> Row:
    rows: list[Row] = []
    errors: list[str] = []
    if f.source in ("all", "local"):
        rows += load_local(conn, school_id, student_id, f)
    if f.source in ("all", "rmp"):
        rmp_rows, errors = load_rmp(conn, school_id, f)
        rows += rmp_rows
    if f.kind != "all":
        rows = [row for row in rows if row["kind"] == f.kind]
    cutoff = semester_cutoff(conn, school_id) if opt.recent_semesters_only else None
    rows = rf.apply_inclusion(rows, opt, cutoff)
    result = _page(rf.apply_view(rows, f), f, opt, limit, offset)
    result["summary"] = rf.summarize(rows, opt.include_rmp_in_score)
    result["tags_present"] = sorted({tag.lower() for row in rows for tag in row["tags"]})
    result["rmp_errors"] = errors
    return result


def find_targets(conn: Conn, school_id: int, q: str) -> Row:
    like = f"%{q.strip()}%"
    squashed = f"%{q.strip().replace(' ', '')}%"
    professors = conn.execute(
        "SELECT i.instructor_id, i.instructor_fname || ' ' || i.instructor_lnames AS name, "
        "d.department_name FROM Instructors i "
        "JOIN Departments d ON d.department_id = i.instructor_department "
        "WHERE d.school_id = %s AND (i.instructor_fname || ' ' || i.instructor_lnames) ILIKE %s "
        "ORDER BY name LIMIT 25",
        (school_id, like),
    ).fetchall()
    courses = conn.execute(
        "SELECT c.course_id, c.course_code || ' ' || c.course_number AS code, c.course_name "
        "FROM Courses c JOIN Departments d ON d.department_id = c.department_id "
        "WHERE d.school_id = %s AND (c.course_name ILIKE %s "
        "OR REPLACE(c.course_code || c.course_number, ' ', '') ILIKE %s) ORDER BY code LIMIT 25",
        (school_id, like, squashed),
    ).fetchall()
    dining = conn.execute(
        "SELECT dn.dining_id, dn.dining_name FROM Dining dn "
        "JOIN Locations l ON l.location_id = dn.location_id "
        "WHERE l.school_id = %s AND dn.dining_name ILIKE %s ORDER BY dn.dining_name LIMIT 25",
        (school_id, like),
    ).fetchall()
    resources = [kind for kind in rf.RESOURCE_TYPES if q.strip().lower() in kind.lower()]
    return {
        "professors": professors,
        "courses": courses,
        "dining": dining,
        "resource_types": resources,
    }


def course_instructors(conn: Conn, school_id: int, course_id: int) -> list[Row]:
    return conn.execute(
        "SELECT DISTINCT i.instructor_id, "
        "i.instructor_fname || ' ' || i.instructor_lnames AS name "
        "FROM Offerings o JOIN Instructors i ON i.instructor_id = o.primary_instructor "
        "WHERE o.course_id = %s AND o.school_id = %s ORDER BY name",
        (course_id, school_id),
    ).fetchall()


def instructor_averages(conn: Conn, school_id: int) -> list[Row]:
    """Average app rating per instructor (RateMyProfessors is only fetched per scope)."""
    return conn.execute(
        "SELECT re.instructor_id, ROUND(AVG(rg.rating), 1)::float AS average, COUNT(*) AS count "
        "FROM Reviews_educational re JOIN Reviews_generic rg ON rg.review_id = re.review_id "
        "WHERE rg.school_id = %s AND rg.deleted_timestamp IS NULL "
        "AND re.instructor_id IS NOT NULL GROUP BY re.instructor_id",
        (school_id,),
    ).fetchall()


def instructor_name(conn: Conn, instructor_id: int) -> str:
    row = conn.execute(
        "SELECT instructor_fname || ' ' || instructor_lnames AS name FROM Instructors "
        "WHERE instructor_id = %s",
        (instructor_id,),
    ).fetchone()
    return row["name"] if row else "Unknown"


def _educational_target(conn: Conn, school_id: int, body: NewReview) -> tuple[int, int]:
    instructor_id = body.instructor_id
    if body.offering_id is not None:
        offering = conn.execute(
            "SELECT primary_instructor FROM Offerings WHERE offering_id = %s AND school_id = %s",
            (body.offering_id, school_id),
        ).fetchone()
        if offering is None:
            raise HTTPException(status_code=404, detail="offering not found")
        instructor_id = instructor_id or offering["primary_instructor"]
    if instructor_id is None:
        raise HTTPException(status_code=422, detail="offering_id or instructor_id is required")
    dept = conn.execute(
        "SELECT i.instructor_department FROM Instructors i "
        "JOIN Departments d ON d.department_id = i.instructor_department "
        "WHERE i.instructor_id = %s AND d.school_id = %s",
        (instructor_id, school_id),
    ).fetchone()
    if dept is None:
        raise HTTPException(status_code=404, detail="instructor not found")
    return instructor_id, dept["instructor_department"]


def _check_dining(conn: Conn, school_id: int, body: NewReview) -> None:
    found = conn.execute(
        "SELECT 1 FROM Dining dn JOIN Locations l ON l.location_id = dn.location_id "
        "WHERE dn.dining_id = %s AND l.school_id = %s",
        (body.dining_id, school_id),
    ).fetchone()
    if found is None or not body.ordered_items:
        detail = "a valid dining_id and at least one ordered item are required"
        raise HTTPException(status_code=422, detail=detail)


def _insert_dining(conn: Conn, review_id: int, body: NewReview) -> None:
    spent = f"[{body.spent_min},{max(body.spent_max, body.spent_min + 1)})"
    conn.execute(
        "INSERT INTO Reviews_dining (review_id, dining_id, ordered_items, diner_count, "
        "spent_range, order_method, cleanliness_rating, service_rating, spiciness_rating, "
        "recommended_food, avoid_food, accommodates_diets, drive_through, quick_service, "
        "recommend_couples, recommend_groups) "
        "VALUES (%s,%s,%s,%s,%s::int4range,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (
            review_id,
            body.dining_id,
            body.ordered_items,
            body.diner_count,
            spent,
            body.order_method,
            body.cleanliness_rating,
            body.service_rating,
            body.spiciness_rating,
            body.recommended_food,
            body.avoid_food,
            body.accommodates_diets,
            body.drive_through,
            body.quick_service,
            body.recommend_couples,
            body.recommend_groups,
        ),
    )


def _insert_subtype(
    conn: Conn, review_id: int, student_id: int, body: NewReview, target: tuple[int, int]
) -> None:
    if body.kind == "educational":
        conn.execute(
            "INSERT INTO Reviews_educational (review_id, student_id, offering_id, instructor_id, "
            "department_id, class_method, student_tips) VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (
                review_id,
                student_id,
                body.offering_id,
                target[0],
                target[1],
                body.class_method,
                body.student_tips,
            ),
        )
    elif body.kind == "dining":
        _insert_dining(conn, review_id, body)
    else:
        conn.execute(
            "INSERT INTO Reviews_resources (review_id, resource_type, campus_staff) "
            "VALUES (%s,%s,%s)",
            (review_id, body.resource_type, body.campus_staff),
        )


def _check_target(conn: Conn, school_id: int, body: NewReview) -> tuple[int, int]:
    if body.kind == "educational":
        return _educational_target(conn, school_id, body)
    if body.kind == "dining":
        _check_dining(conn, school_id, body)
    elif body.resource_type not in rf.RESOURCE_TYPES:
        raise HTTPException(status_code=422, detail="invalid resource_type")
    return (0, 0)


def create_review(conn: Conn, student_id: int, school_id: int, body: NewReview) -> Row:
    target = _check_target(conn, school_id, body)
    anonymous_username = rf.make_anon_username() if body.anonymous else None
    try:
        review = _one(
            conn,
            "INSERT INTO Reviews_generic (student_id, school_id, rating, review_tags, "
            "review_title, review_comment, anonymous, anonymous_username) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING review_id",
            (
                student_id,
                school_id,
                body.rating,
                body.tags,
                body.title,
                body.comment,
                body.anonymous,
                anonymous_username,
            ),
        )
        _insert_subtype(conn, review["review_id"], student_id, body, target)
    except psycopg.errors.UniqueViolation as exc:
        raise HTTPException(status_code=409, detail="You already reviewed this") from exc
    return {"review_id": review["review_id"], "anonymous_username": anonymous_username}


def cast_vote(conn: Conn, student_id: int, school_id: int, review_id: int, value: int) -> Row:
    review = conn.execute(
        "SELECT student_id FROM Reviews_generic WHERE review_id = %s AND school_id = %s "
        "AND deleted_timestamp IS NULL",
        (review_id, school_id),
    ).fetchone()
    if review is None:
        raise HTTPException(status_code=404, detail="review not found")
    if review["student_id"] == student_id:
        raise HTTPException(status_code=403, detail="You can't vote on your own review")
    conn.execute(
        "DELETE FROM Review_votes WHERE review_id = %s AND voter_id = %s", (review_id, student_id)
    )
    if value != 0:
        conn.execute(
            "INSERT INTO Review_votes (review_id, voter_id, is_upvote) VALUES (%s,%s,%s)",
            (review_id, student_id, value == 1),
        )
    counts = _one(
        conn,
        "SELECT upvote_count, downvote_count FROM Reviews_generic WHERE review_id = %s",
        (review_id,),
    )
    return {"up": counts["upvote_count"], "down": counts["downvote_count"], "my_vote": value}
