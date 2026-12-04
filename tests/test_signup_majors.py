import pytest
from fastapi import HTTPException

from services.auth_service import _resolve_majors


def test_majors_become_names_and_the_first_decides_the_degree_level():
    programs = [
        {"value": "1107:3", "label": "Computer Science - Bachelor's", "degree_level": "Bachelor's"},
        {"value": "2701:5", "label": "Mathematics - Master's", "degree_level": "Master's"},
        {"value": "5001:2", "label": "Art - Associate", "degree_level": None},
    ]

    assert _resolve_majors([], programs) == ([], None)
    assert _resolve_majors(["1107:3", "2701:5"], programs) == (
        ["Computer Science - Bachelor's", "Mathematics - Master's"],
        "Bachelor's",
    )
    assert _resolve_majors(["5001:2"], programs) == (["Art - Associate"], None)


def test_majors_must_come_from_the_institutions_list():
    with pytest.raises(HTTPException) as caught:
        _resolve_majors(["not-listed"], [{"value": "1107:3", "label": "CS", "degree_level": None}])

    assert caught.value.status_code == 400
