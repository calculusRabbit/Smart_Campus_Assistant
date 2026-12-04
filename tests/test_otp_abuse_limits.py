import pytest
from fastapi import HTTPException

from services import institution_identity as identity
from services import verification_service as service

IDENTITY = {"domains": ["example.edu"]}


def test_each_address_gets_five_codes_an_hour():
    for _ in range(5):
        service._limit_otp_email(1, "a@example.edu")

    with pytest.raises(HTTPException) as caught:
        service._limit_otp_email(2, "a@example.edu")

    assert caught.value.status_code == 429
    assert int(caught.value.headers["Retry-After"]) > 0
    service._limit_otp_email(2, "b@example.edu")


def test_each_student_gets_fifteen_emails_a_day():
    for number in range(15):
        service._limit_otp_email(7, f"u{number}@example.edu")

    with pytest.raises(HTTPException) as caught:
        service._limit_otp_email(7, "z@example.edu")

    assert caught.value.status_code == 429


@pytest.mark.parametrize("email", ["a+b@example.edu", " A+1@Example.edu"])
def test_plus_tagged_addresses_are_refused(email):
    with pytest.raises(HTTPException) as caught:
        identity.require_institution_email(email, IDENTITY)

    assert caught.value.status_code == 400


@pytest.mark.parametrize("email", ["a.b@example.edu", "student9@mail.example.edu"])
def test_plain_addresses_still_pass(email):
    assert identity.require_institution_email(email, IDENTITY) == email
