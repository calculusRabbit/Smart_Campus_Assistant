import re
from datetime import UTC, date, datetime, timedelta

from services import review_filters as rf
from services import rmp

NOW = datetime(2026, 12, 3, tzinfo=UTC)


def make_row(source="local", rating=4.0, net=0, days_old=10, tags=None, comment="fine class"):
    return rf.finish(
        {
            "source": source,
            "kind": "educational",
            "rating": rating,
            "title": "title",
            "comment": comment,
            "tags": tags or [],
            "submitted": NOW - timedelta(days=days_old),
            "net": net,
            "offering_id": None,
            "details": {"difficulty": 3.0} if source == "rmp" else {},
        }
    )


def test_anonymous_username_matches_populator_convention():
    for _ in range(50):
        assert re.fullmatch(r"[A-Za-z]+_[A-Za-z]+[0-9]{2}", rf.make_anon_username())


def test_exclude_negative_keeps_unvoted_rmp_reviews():
    rows = [make_row(net=-1), make_row(net=2), make_row("rmp", net=None)]
    opt = rf.Options(exclude_negative=True)
    assert len(rf.apply_inclusion(rows, opt, None, NOW)) == 2


def test_max_age_and_semester_cutoffs():
    rows = [make_row(days_old=30), make_row(days_old=400), make_row(days_old=3000)]
    assert len(rf.apply_inclusion(rows, rf.Options(max_age_years=10), None, NOW)) == 3
    assert len(rf.apply_inclusion(rows, rf.Options(max_age_years=1), None, NOW)) == 1
    cutoff = NOW - timedelta(days=200)
    opt = rf.Options(recent_semesters_only=True)
    assert len(rf.apply_inclusion(rows, opt, cutoff, NOW)) == 1


def test_score_can_leave_out_rmp():
    rows = [make_row(rating=5.0), make_row("rmp", rating=1.0)]
    assert rf.summarize(rows, True)["score"] == 3.0
    assert rf.summarize(rows, False)["score"] == 5.0


def test_keyword_phrase_and_tag_filters():
    rows = [
        make_row(comment="Very clear lectures", tags=["Fair grading"]),
        make_row(comment="clear but boring"),
    ]
    assert len(rf.apply_view(rows, rf.Filters(q='"clear lectures"'))) == 1
    assert len(rf.apply_view(rows, rf.Filters(tags=["fair grading"]))) == 1
    assert len(rf.apply_view(rows, rf.Filters(q="clear boring"))) == 1


def test_date_rating_and_net_filters():
    rows = [make_row(rating=2.0, days_old=5, net=-2), make_row(rating=5.0, days_old=500, net=4)]
    assert len(rf.apply_view(rows, rf.Filters(min_rating=3))) == 1
    assert len(rf.apply_view(rows, rf.Filters(min_net=0))) == 1
    since = (NOW - timedelta(days=100)).date()
    assert len(rf.apply_view(rows, rf.Filters(since=since))) == 1
    assert len(rf.apply_view(rows, rf.Filters(until=date(2020, 1, 1)))) == 0


def test_sorting():
    rows = [make_row(rating=3.0, days_old=1), make_row(rating=5.0, days_old=9)]
    assert rf.sort_rows(rows, "rating", "desc")[0]["rating"] == 5.0
    assert rf.sort_rows(rows, "date", "desc")[0]["rating"] == 3.0


def test_rmp_review_conversion():
    item = {
        "helpful": 5,
        "clarity": 4,
        "difficulty": 3,
        "comment": " Tough but fair ",
        "class": "WRIT340",
        "date": "2012-01-02 00:35:24 +0000 UTC",
    }
    review = rmp.to_review(item)
    assert review is not None
    assert review["rating"] == 4.5
    assert review["course_code"] == "WRIT340"
    assert review["submitted"] == datetime(2012, 1, 2, 0, 35, 24, tzinfo=UTC)
    assert rmp.to_review({"comment": "no scores"}) is None
