from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict

from auth import require_open_student
from database import get_connection
from services import review_filters as rf
from services import reviews as svc
from services.review_models import NewReview

router = APIRouter(prefix="/reviews", tags=["reviews"])
Student = Annotated[dict, Depends(require_open_student)]


def get_options(
    mix_rmp: bool = False,
    include_rmp_in_score: bool = True,
    exclude_negative: bool = False,
    max_age_years: Annotated[float | None, Query(gt=0, le=100)] = None,
    recent_semesters_only: bool = False,
) -> rf.Options:
    return rf.Options(
        mix_rmp, include_rmp_in_score, exclude_negative, max_age_years, recent_semesters_only
    )


def get_filters(
    kind: Literal["all", "educational", "dining", "resource"] = "all",
    source: Literal["all", "local", "rmp"] = "all",
    instructor_id: int | None = None,
    course_id: int | None = None,
    offering_id: int | None = None,
    dining_id: int | None = None,
    resource_type: str | None = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    tags: Annotated[list[str] | None, Query(max_length=10)] = None,
    min_rating: Annotated[float | None, Query(ge=1, le=5)] = None,
    max_rating: Annotated[float | None, Query(ge=1, le=5)] = None,
    since: date | None = None,
    until: date | None = None,
    min_net: int | None = None,
    sort: Literal["date", "rating", "net"] = "date",
    order: Literal["asc", "desc"] = "desc",
) -> rf.Filters:
    return rf.Filters(
        kind=kind,
        source=source,
        instructor_id=instructor_id,
        course_id=course_id,
        offering_id=offering_id,
        dining_id=dining_id,
        resource_type=resource_type,
        q=q,
        tags=tags or [],
        min_rating=min_rating,
        max_rating=max_rating,
        since=since,
        until=until,
        min_net=min_net,
        sort=sort,
        order=order,
    )


def school_of(conn: svc.Conn, user: dict) -> int:
    school_id = svc.student_school(conn, user["student_id"])
    if school_id is None:
        raise HTTPException(status_code=403, detail="no school enrolment found")
    return school_id


@router.get("/options")
def review_options(_user: Student) -> dict:
    return {
        "tags": rf.TAG_SUGGESTIONS,
        "resource_types": rf.RESOURCE_TYPES,
        "diets": rf.DIETS,
        "order_methods": rf.ORDER_METHODS,
        "class_methods": rf.CLASS_METHODS,
    }


@router.get("/search")
def search_targets(user: Student, q: Annotated[str, Query(max_length=80)] = "") -> dict:
    with get_connection() as conn:
        return svc.find_targets(conn, school_of(conn, user), q)


@router.get("/averages")
def instructor_averages(user: Student) -> dict:
    with get_connection() as conn:
        return {"averages": svc.instructor_averages(conn, school_of(conn, user))}


@router.get("/courses/{course_id}/instructors")
def course_instructors(course_id: int, user: Student) -> dict:
    with get_connection() as conn:
        return {"instructors": svc.course_instructors(conn, school_of(conn, user), course_id)}


@router.get("")
def list_reviews(
    user: Student,
    f: Annotated[rf.Filters, Depends(get_filters)],
    opt: Annotated[rf.Options, Depends(get_options)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict:
    with get_connection() as conn:
        school_id = school_of(conn, user)
        return svc.run_search(conn, school_id, user["student_id"], f, opt, limit, offset)


@router.get("/compare")
def compare_professors(
    user: Student,
    instructor_ids: Annotated[list[int], Query(min_length=2, max_length=4)],
    opt: Annotated[rf.Options, Depends(get_options)],
    course_id: int | None = None,
) -> dict:
    professors = []
    with get_connection() as conn:
        school_id = school_of(conn, user)
        for instructor_id in instructor_ids:
            f = rf.Filters(kind="educational", instructor_id=instructor_id, course_id=course_id)
            result = svc.run_search(conn, school_id, user["student_id"], f, opt, 1, 0)
            professors.append(
                {
                    "instructor_id": instructor_id,
                    "name": svc.instructor_name(conn, instructor_id),
                    "summary": result["summary"],
                    "rmp_errors": result["rmp_errors"],
                }
            )
    return {"course_id": course_id, "professors": professors}


@router.post("", status_code=201)
def create_review(body: NewReview, user: Student) -> dict:
    with get_connection() as conn:
        school_id = school_of(conn, user)
        return svc.create_review(conn, user["student_id"], school_id, body)


class VoteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: Literal[-1, 0, 1]


@router.post("/{review_id}/vote")
def vote(review_id: int, body: VoteIn, user: Student) -> dict:
    with get_connection() as conn:
        school_id = school_of(conn, user)
        return svc.cast_vote(conn, user["student_id"], school_id, review_id, body.value)
