# filtering, sorting and scoring of review rows

import re
import secrets
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any

Row = dict[str, Any]

EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
DAYS_PER_YEAR = 365.25
RECENT_DAYS = 730
ANON_FIELDS = ("student", "campus", "uni", "college", "whistleblower", "reviewer", "critic")

TAG_SUGGESTIONS = {
    "educational": [
        "clear lectures",
        "helpful office hours",
        "fair grading",
        "extra credit",
        "engaging",
        "would take again",
        "tough grader",
        "lots of homework",
        "exam heavy",
        "attendance mandatory",
        "group projects",
        "hard to reach",
    ],
    "dining": [
        "would eat here again",
        "good value",
        "fast service",
        "large portions",
        "fresh",
        "clean",
        "long wait",
        "overpriced",
        "small portions",
        "bland",
    ],
    "resource": [
        "helpful staff",
        "easy to find",
        "reliable",
        "responsive",
        "crowded",
        "outdated",
        "slow response",
        "confusing",
    ],
}
RESOURCE_TYPES = [
    "academic",
    "campus facilities",
    "tech support",
    "parking",
    "internet/WiFi",
    "management",
    "club/org",
    "fundraising",
]
DIETS = [
    "halal",
    "vegan",
    "vegetarian",
    "hindu",
    "pescetarian",
    "kosher",
    "lactose-intolerant",
    "gluten-free",
]
ORDER_METHODS = ["dine-in", "drive-through", "pickup", "delivery", "other app delivery"]
CLASS_METHODS = ["in-person", "hybrid", "online", "online with in-person exams"]


@dataclass
class Options:
    # choices that change which reviews count (display and score)

    mix_rmp: bool = False
    include_rmp_in_score: bool = True
    exclude_negative: bool = False
    max_age_years: float | None = None
    recent_semesters_only: bool = False


@dataclass
class Filters:
    # scope (what's reviewed) and view filters (what's shown)

    kind: str = "all"
    source: str = "all"
    instructor_id: int | None = None
    course_id: int | None = None
    offering_id: int | None = None
    dining_id: int | None = None
    resource_type: str | None = None
    q: str | None = None
    tags: list[str] = field(default_factory=list)
    min_rating: float | None = None
    max_rating: float | None = None
    since: date | None = None
    until: date | None = None
    min_net: int | None = None
    sort: str = "date"
    order: str = "desc"


def make_anon_username() -> str:
    # same convention as the dummy data populator: Word_Word plus two digits
    first = secrets.choice(ANON_FIELDS).title()
    second = secrets.choice(ANON_FIELDS).title()
    return f"{first}_{second}{secrets.randbelow(100):02d}"


def finish(row: Row) -> Row:
    # add the lower-cased text blob that keyword search looks at
    details = row["details"]
    parts = [
        row["title"],
        row["comment"],
        " ".join(row["tags"]),
        row.get("instructor_name") or "",
        row.get("course_code") or "",
        row.get("dining_name") or "",
        row.get("resource_type") or "",
        str(details.get("student_tips") or ""),
        " ".join(details.get("ordered_items") or []),
        " ".join(details.get("recommended_food") or []),
    ]
    row["_hay"] = " ".join(parts).lower()
    return row


def _excluded(
    row: Row, opt: Options, age_cut: datetime | None, semester_cut: datetime | None
) -> bool:
    when = row["submitted"]
    if opt.exclude_negative and row["net"] is not None and row["net"] < 0:
        return True
    if age_cut is not None and (when is None or when < age_cut):
        return True
    return semester_cut is not None and (when is None or when < semester_cut)


def apply_inclusion(
    rows: list[Row], opt: Options, semester_cut: datetime | None, now: datetime | None = None
) -> list[Row]:
    # options that decide what counts at all (shown and scored)
    now = now or datetime.now(UTC)
    age_cut = None
    if opt.max_age_years:
        age_cut = now - timedelta(days=DAYS_PER_YEAR * opt.max_age_years)
    cutoff = semester_cut if opt.recent_semesters_only else None
    return [row for row in rows if not _excluded(row, opt, age_cut, cutoff)]


def parse_terms(q: str | None) -> list[str]:
    # words, or "quoted phrases", all lower-cased
    return [(phrase or word).lower() for phrase, word in re.findall(r'"([^"]+)"|(\S+)', q or "")]


def _day_start(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, tzinfo=UTC)


def _in_numbers(row: Row, f: Filters) -> bool:
    if f.min_rating is not None and row["rating"] < f.min_rating:
        return False
    if f.max_rating is not None and row["rating"] > f.max_rating:
        return False
    return f.min_net is None or (row["net"] or 0) >= f.min_net


def _in_dates(row: Row, since: datetime | None, until: datetime | None) -> bool:
    when = row["submitted"]
    if since is not None and (when is None or when < since):
        return False
    return until is None or (when is not None and when < until)


def _has_text(row: Row, wanted: set[str], terms: list[str]) -> bool:
    if wanted and not wanted <= {tag.lower() for tag in row["tags"]}:
        return False
    return all(term in row["_hay"] for term in terms)


def apply_view(rows: list[Row], f: Filters) -> list[Row]:
    # filters that only change what's shown, not the score
    since = _day_start(f.since) if f.since else None
    until = _day_start(f.until) + timedelta(days=1) if f.until else None
    wanted = {tag.lower() for tag in f.tags}
    terms = parse_terms(f.q)
    return [
        row
        for row in rows
        if (f.offering_id is None or row["offering_id"] == f.offering_id)
        and _in_numbers(row, f)
        and _in_dates(row, since, until)
        and _has_text(row, wanted, terms)
    ]


def _average(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


def _tally(scored: list[Row]) -> tuple[dict[str, int], dict[str, int]]:
    # star distribution and tag counts
    distribution = {str(star): 0 for star in range(1, 6)}
    tag_counts: dict[str, int] = {}
    for row in scored:
        distribution[str(min(5, max(1, int(row["rating"] + 0.5))))] += 1
        for tag in row["tags"]:
            tag_counts[tag.lower()] = tag_counts.get(tag.lower(), 0) + 1
    return distribution, tag_counts


def summarize(rows: list[Row], include_rmp: bool) -> dict[str, Any]:
    scored = [row for row in rows if include_rmp or row["source"] == "local"]
    recent_cut = datetime.now(UTC) - timedelta(days=RECENT_DAYS)
    distribution, tag_counts = _tally(scored)
    local = [row["rating"] for row in scored if row["source"] == "local"]
    rmp = [row["rating"] for row in scored if row["source"] == "rmp"]
    difficulty = [
        row["details"]["difficulty"]
        for row in rows
        if row["source"] == "rmp" and row["details"].get("difficulty")
    ]
    recent = [
        row["rating"] for row in scored if row["submitted"] and row["submitted"] >= recent_cut
    ]
    return {
        "score": _average([row["rating"] for row in scored]),
        "count": len(scored),
        "local_avg": _average(local),
        "local_count": len(local),
        "rmp_avg": _average(rmp),
        "rmp_count": len(rmp),
        "rmp_included": include_rmp,
        "rmp_difficulty": _average(difficulty),
        "recent_avg": _average(recent),
        "distribution": distribution,
        "top_tags": sorted(tag_counts.items(), key=lambda item: -item[1])[:8],
    }


def sort_rows(rows: list[Row], key: str, order: str) -> list[Row]:
    def by_date(row: Row) -> datetime:
        return row["submitted"] or EPOCH

    def by_key(row: Row) -> tuple[float, datetime]:
        if key == "rating":
            return (row["rating"], by_date(row))
        if key == "net":
            return (float(row["net"] or 0), by_date(row))
        return (by_date(row).timestamp(), by_date(row))

    return sorted(rows, key=by_key, reverse=order == "desc")


def public(rows: list[Row]) -> list[Row]:
    # drop internal fields before sending rows to client
    return [{k: v for k, v in row.items() if k != "_hay"} for row in rows]
