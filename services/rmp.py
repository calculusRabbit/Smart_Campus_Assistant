# live RateMyProfessors lookups

import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import UTC, datetime
from importlib import import_module
from typing import Any

log = logging.getLogger(__name__)

CACHE_TTL = float(os.getenv("RMP_CACHE_SECONDS", "600"))
FETCH_TIMEOUT = float(os.getenv("RMP_TIMEOUT_SECONDS", "20"))
MAX_FANOUT = int(os.getenv("RMP_MAX_FANOUT", "25"))
DATE_FORMATS = ("%Y-%m-%d %H:%M:%S %z", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d")

# (instructor_id, school_name, full_name)
Target = tuple[int, str, str]
RmpReview = dict[str, Any]

_cache: dict[tuple[str, str], tuple[float, list[RmpReview]]] = {}
_schools: dict[str, Any] = {}
_pool = ThreadPoolExecutor(max_workers=8)


def _pick(obj: Any, *names: str) -> Any:
    # first non-None attribute (or dict key) among names
    for name in names:
        value = obj.get(name) if isinstance(obj, dict) else getattr(obj, name, None)
        if value is not None:
            return value
    return None


def _number(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def parse_date(value: Any) -> datetime | None:
    # accepts datetimes and strings like '2012-01-02 00:35:24 +0000 UTC'
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    if not isinstance(value, str):
        return None
    text = value.strip().removesuffix(" UTC")
    for fmt in DATE_FORMATS:
        try:
            parsed = datetime.strptime(text, fmt)
        except ValueError:
            continue
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    return None


def _quality(rating: Any) -> float | None:
    # RMP quality: the rating itself, else the mean of helpful and clarity
    direct = _number(_pick(rating, "rating", "quality"))
    if direct is not None:
        return direct
    parts = [
        value
        for value in (
            _number(_pick(rating, "helpful", "helpful_rating")),
            _number(_pick(rating, "clarity", "clarity_rating")),
        )
        if value is not None
    ]
    return sum(parts) / len(parts) if parts else None


def _net_votes(rating: Any) -> int | None:
    up = _number(_pick(rating, "thumbs_up"))
    down = _number(_pick(rating, "thumbs_down"))
    if up is None or down is None:
        return None
    return int(up - down)


def to_review(rating: Any) -> RmpReview | None:
    quality = _quality(rating)
    if quality is None:
        return None
    course = str(_pick(rating, "class_name", "class", "course") or "").strip()
    return {
        "rating": max(1.0, min(5.0, round(quality, 2))),
        "difficulty": _number(_pick(rating, "difficulty")),
        "comment": str(_pick(rating, "comment") or "").strip(),
        "course_code": course or None,
        "submitted": parse_date(_pick(rating, "date", "created_at")),
        "tags": list(_pick(rating, "tags") or []),
        "net_votes": _net_votes(rating),
    }


def _ratings_for(match: Any) -> list[Any]:
    # per-review ratings: RateMyProfessorAPI if it has them, else the Database API
    getter = getattr(match, "get_ratings", None)
    if callable(getter):
        try:
            return list(getter())
        except Exception:  # fall back to the second library
            log.info("get_ratings failed, using RateMyProfessor_Database_APIs")
    database = import_module("RateMyProfessor_Database_APIs")
    professor = database.fetch_a_professor(int(match.id))
    return list(_pick(professor, "ratings") or [])


def _fetch_one(school_name: str, full_name: str) -> list[RmpReview]:
    finder = import_module("ratemyprofessor")
    school = _schools.get(school_name)
    if school is None:
        school = finder.get_school_by_name(school_name)
        if school is None:
            return []
        _schools[school_name] = school
    match = finder.get_professor_by_school_and_name(school, full_name)
    if match is None:
        return []
    reviews = (to_review(item) for item in _ratings_for(match))
    return [review for review in reviews if review is not None]


def fetch_cached(school_name: str, full_name: str) -> list[RmpReview]:
    key = (school_name, full_name)
    hit = _cache.get(key)
    if hit is not None and time.monotonic() - hit[0] < CACHE_TTL:
        return hit[1]
    result = _fetch_one(school_name, full_name)
    _cache[key] = (time.monotonic(), result)
    return result


def fetch_many(targets: list[Target]) -> tuple[dict[int, list[RmpReview]], list[str]]:
    # fetch in parallel, never raises errors, failures come back as messages
    futures = {
        _pool.submit(fetch_cached, school, name): (iid, name) for iid, school, name in targets
    }
    done, pending = wait(futures, timeout=FETCH_TIMEOUT)
    errors = [f"RateMyProfessors timed out for {futures[f][1]}" for f in pending]
    results: dict[int, list[RmpReview]] = {}
    for future in done:
        iid, name = futures[future]
        try:
            results[iid] = future.result()
        except Exception as exc:  # a broken scraper must not break the page
            log.warning("RMP fetch failed for %s: %s", name, exc)
            errors.append(f"RateMyProfessors unavailable for {name}")
    return results, errors
