import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from services import institution_identity as identity
from services import rate_limit
from services import verification_service as service

SCORECARD = {
    "id": 1,
    "name": "Example University",
    "city": "Wichita",
    "state": "KS",
    "school_url": "www.example.edu",
}
IDENTITY = {"domains": ["example.edu"]}
SCHOOL = {"school_id": 7, "scorecard_id": 1}
USER = {"username": "student_1", "student_id": 1}
FLAG = {"email": "jane.doe@example.edu", "reasons": ["first.last-style name"]}


def candidate(**changes):
    return {
        "id": 1,
        "name": "Example University",
        "aliases": ["Example U"],
        "country_code": "US",
        "state": "KS",
        "city": "Wichita",
        "website": "https://example.edu",
        "domains": ["example.edu"],
        "status": "active",
    } | changes


class FakeResponse:
    def __init__(self, status_code, headers=None, body=None):
        self.status_code = status_code
        self.headers = headers or {}
        self._body = body or {}

    def json(self):
        return self._body

    def raise_for_status(self):
        pass


def resolve(rows, scorecard=SCORECARD):
    with patch.object(identity, "search_universities", return_value=rows):
        return identity.resolve_identity(scorecard)


class NameMatchTests(unittest.TestCase):
    def test_name_alone_is_enough(self):
        row = candidate(city="Elsewhere", website="https://other.org")
        self.assertEqual(resolve([row])["id"], 1)

    def test_scorecard_needs_only_a_name(self):
        self.assertEqual(resolve([candidate()], {"id": 1, "name": "Example University"})["id"], 1)

    def test_alias_the_and_ampersand(self):
        scorecard = {"name": "The Example & Co University", "state": "KS"}
        self.assertTrue(
            identity.same_institution(scorecard, candidate(name="Example and Co University"))
        )
        self.assertTrue(identity.same_institution({"name": "Example U"}, candidate()))

    def test_state_contradiction_is_rejected(self):
        with self.assertRaises(HTTPException):
            resolve([candidate(state="MO")])

    def test_ties_are_broken_by_city_then_main_campus(self):
        self.assertEqual(resolve([candidate(id=1, city="Other"), candidate(id=2)])["id"], 2)

        rows = [
            candidate(id=1, city="X", website="x.org", parent_id=5),
            candidate(id=2, city="Y", website="y.org"),
        ]
        self.assertEqual(resolve(rows)["id"], 2)

    def test_unresolved_tie_fails_closed(self):
        with self.assertRaises(HTTPException):
            resolve([candidate(id=1), candidate(id=2)])

    def test_inactive_foreign_or_domainless_records_fail(self):
        for row in (
            candidate(status="closed"),
            candidate(country_code="CA"),
            candidate(domains=[]),
        ):
            with self.assertRaises(HTTPException):
                resolve([row])

    def test_fuzzy_needs_same_state_and_a_clear_winner(self):
        typo = {"id": 1, "name": "Examplle University", "state": "KS"}
        self.assertEqual(resolve([candidate()], typo)["id"], 1)

        for row in (candidate(state=""), candidate(state="MO")):
            with self.assertRaises(HTTPException):
                resolve([row], typo)

        with self.assertRaises(HTTPException):
            resolve([candidate(id=1), candidate(id=2)], typo)


class StaffFormatTests(unittest.TestCase):
    def test_flagged_formats(self):
        for email in (
            "jane.doe@example.edu",
            "jane_doe@example.edu",
            "jane-doe@example.edu",
            "jane.q.doe@example.edu",
            "jane.doe+tag@example.edu",
            "payroll@example.edu",
            "dr.smith@example.edu",
            "prof.lee@example.edu",
            "helpdesk@example.edu",
            "adjunct.jones@example.edu",
            "alumni@example.edu",
            "jane1@faculty.example.edu",
            "x1@staff.example.edu",
        ):
            with self.subTest(email=email):
                self.assertTrue(service.staff_reasons(email))

    def test_student_style_addresses_are_not_flagged(self):
        for email in (
            "js1234@example.edu",
            "jsmith42@example.edu",
            "ab1234@mail.example.edu",
            "jane.doe@students.example.edu",
            "jsmith@student.example.edu",
        ):
            with self.subTest(email=email):
                self.assertEqual(service.staff_reasons(email), [])

    def test_student_subdomain_does_not_hide_role_words(self):
        self.assertTrue(service.staff_reasons("payroll@students.example.edu"))
        self.assertTrue(service.staff_reasons("x1@faculty.students.example.edu"))

    def test_affiliations(self):
        for roles in ({"faculty"}, {"staff", "student"}, {"employee"}):
            self.assertTrue(service.staff_affiliation(roles))

        for roles in ({"student", "employee"}, {"student"}, set()):
            self.assertFalse(service.staff_affiliation(roles))


def connection(row=None):
    conn = MagicMock()
    conn.execute.return_value.fetchone.return_value = row
    manager = MagicMock()
    manager.__enter__.return_value = conn
    manager.__exit__.return_value = False
    return manager, conn


class FlaggedOtpTests(unittest.TestCase):
    def start(self, email, roles=None):
        manager, conn = connection()

        with (
            patch.object(service, "get_connection", return_value=manager),
            patch.object(service, "_school_identity", return_value=(SCHOOL, IDENTITY)),
            patch.object(service, "_lock_account"),
            patch.object(service, "school_for", return_value=SCHOOL),
            patch.object(service, "_pending_manual", return_value=False),
            patch.object(service, "_sso_roles", return_value=roles),
            patch.object(service, "send_email") as send,
        ):
            return service.start_otp(USER, email), conn, send

    def test_flagged_address_gets_no_code(self):
        result, conn, send = self.start("jane.doe@example.edu")

        self.assertTrue(result["flagged"])
        self.assertFalse(result["sent"])
        self.assertTrue(result["manual_available"])
        send.assert_not_called()

        sql = " ".join(call.args[0] for call in conn.execute.call_args_list)
        self.assertIn("Verification_flags", sql)
        self.assertNotIn("Enrollment_otps", sql)

    def test_flagged_address_with_student_sso_gets_a_code(self):
        result, _, send = self.start("jane.doe@example.edu", {"student"})

        self.assertTrue(result["sent"])
        send.assert_called_once()

    def test_unflagged_address_clears_old_flag(self):
        result, conn, _ = self.start("js1234@example.edu")

        self.assertTrue(result["sent"])
        self.assertTrue(
            any("DELETE FROM Verification_flags" in c.args[0] for c in conn.execute.call_args_list)
        )

    def complete(self, email, roles):
        conn = MagicMock()

        with (
            patch.object(service, "_pending_manual", return_value=False),
            patch.object(service, "_sso_roles", return_value=roles),
        ):
            return service._complete_verified_otp(conn, 1, email, SCHOOL), conn

    def test_flagged_code_without_any_sso_is_not_approved(self):
        result, conn = self.complete("jane.doe@example.edu", None)

        self.assertTrue(result["flagged"])
        self.assertNotIn("manual_only", result)
        self.assertNotIn("approved", result)
        self.assertFalse(
            any("account_status = 'open'" in c.args[0] for c in conn.execute.call_args_list)
        )

    def test_flagged_code_after_sso_without_student_is_manual_only(self):
        result, conn = self.complete("jane.doe@example.edu", {"member"})

        self.assertTrue(result["manual_only"])
        self.assertNotIn("approved", result)
        self.assertFalse(
            any("account_status = 'open'" in c.args[0] for c in conn.execute.call_args_list)
        )

    def test_unflagged_code_is_approved_with_or_without_student_sso(self):
        for roles in (None, set(), {"member"}, {"student"}):
            result, _ = self.complete("js1234@example.edu", roles)
            self.assertTrue(result["approved"])

    def test_staff_sso_beats_a_correct_code(self):
        with patch.object(service, "require_manual", return_value={"manual_required": True}):
            result, _ = self.complete("js1234@example.edu", {"staff"})

        self.assertTrue(result["manual_required"])

    def test_flagged_address_after_sso_without_student_is_manual_only(self):
        for roles in (set(), {"member"}):
            result, conn, send = self.start("jane.doe@example.edu", roles)

            self.assertTrue(result["flagged"])
            self.assertTrue(result["manual_only"])
            self.assertFalse(result["sent"])
            send.assert_not_called()

            sql = " ".join(call.args[0] for call in conn.execute.call_args_list)
            self.assertNotIn("Enrollment_otps", sql)
            self.assertNotIn("INSERT INTO Authentications", sql)

    def test_unflagged_address_is_not_restricted_by_sso_without_student(self):
        for roles in (set(), {"member"}):
            result, _, send = self.start("js1234@example.edu", roles)

            self.assertTrue(result["sent"])
            send.assert_called_once()


class FlaggedSsoTests(unittest.TestCase):
    def apply(self, roles, matched=True, flag=None):
        with (
            patch.object(service, "_flag_for", return_value=flag),
            patch.object(service, "_pending_manual", return_value=False),
            patch.object(
                service, "require_manual", return_value={"manual_required": True}
            ) as manual,
        ):
            parsed = {"entity_id": "e", "identifier": None, "roles": roles}
            return service._apply_studid(MagicMock(), 1, SCHOOL, parsed, matched), manual

    def test_student_affiliation_continues_to_otp_with_the_email(self):
        result, manual = self.apply(["student"], flag=FLAG)

        self.assertTrue(result["email_required"])
        self.assertEqual(result["email"], FLAG["email"])
        manual.assert_not_called()

    def test_no_student_affiliation_is_manual_only_for_a_flagged_email(self):
        for roles in ([], ["member"]):
            result, manual = self.apply(roles, flag=FLAG)

            self.assertTrue(result["manual_only"])
            self.assertNotIn("email_required", result)
            manual.assert_not_called()

    def test_unmatched_institution_is_manual_only_for_a_flagged_email(self):
        result, manual = self.apply(["student"], matched=False, flag=FLAG)

        self.assertTrue(result["manual_only"])
        manual.assert_not_called()

    def test_staff_affiliation_still_creates_a_manual_review(self):
        result, manual = self.apply(["staff"], flag=FLAG)

        self.assertTrue(result["manual_required"])
        manual.assert_called_once()

    def test_unflagged_user_without_student_role_still_gets_otp(self):
        result, manual = self.apply([], flag=None)

        self.assertTrue(result["email_required"])
        manual.assert_not_called()


class StudidRateLimitTests(unittest.TestCase):
    def setUp(self):
        service.STUDID_BUDGETS = {
            "POST": rate_limit.SlidingWindow(18, 60),
            "GET": rate_limit.SlidingWindow(200, 60),
        }

    def call(self, response):
        with patch.object(service.httpx, "request", return_value=response):
            return service._studid_request("POST", "auth/verification")

    def test_429_defaults_to_one_minute_and_does_not_mention_otp(self):
        with self.assertRaises(HTTPException) as caught:
            self.call(FakeResponse(429))

        self.assertEqual(caught.exception.status_code, 429)
        self.assertEqual(caught.exception.headers["Retry-After"], "60")
        self.assertNotIn("OTP", caught.exception.detail)

    def test_retry_after_header_is_used_and_clamped(self):
        for header, expected in (("90", "90"), ("1", "10"), ("99999", "300"), ("soon", "60")):
            with self.subTest(header=header), self.assertRaises(HTTPException) as caught:
                self.call(FakeResponse(429, {"Retry-After": header}))

            self.assertEqual(caught.exception.headers["Retry-After"], expected)

    def test_server_errors_stay_503(self):
        response = FakeResponse(500)
        response.raise_for_status = MagicMock(
            side_effect=service.httpx.HTTPStatusError(
                "boom", request=MagicMock(), response=MagicMock()
            )
        )

        with self.assertRaises(HTTPException) as caught:
            self.call(response)

        self.assertEqual(caught.exception.status_code, 503)

    def test_local_budget_stops_requests_before_the_network(self):
        service.STUDID_BUDGETS["POST"] = rate_limit.SlidingWindow(2, 60)

        with patch.object(service.httpx, "request", return_value=FakeResponse(200)) as request:
            service._studid_request("POST", "a")
            service._studid_request("POST", "a")

            with self.assertRaises(HTTPException) as caught:
                service._studid_request("POST", "a")

        self.assertEqual(request.call_count, 2)
        self.assertEqual(caught.exception.status_code, 429)
        self.assertGreaterEqual(int(caught.exception.headers["Retry-After"]), 5)

    def test_sliding_window(self):
        window = rate_limit.SlidingWindow(2, 60)

        self.assertEqual([window.reserve(), window.reserve()], [0, 0])
        self.assertGreater(window.reserve(), 0)


class AccountGuardTests(unittest.TestCase):
    def manual(self, account):
        conn = MagicMock()
        conn.execute.return_value.fetchone.side_effect = [account, None]

        return service.require_manual(conn, 1, "reason")

    def test_open_account_cannot_request_manual_review(self):
        with self.assertRaises(HTTPException) as caught:
            self.manual({"account_status": "open", "account_denied": 0})

        self.assertEqual(caught.exception.status_code, 409)

    def test_too_many_denials_blocks_manual_review(self):
        with self.assertRaises(HTTPException) as caught:
            self.manual({"account_status": "denied", "account_denied": 3})

        self.assertEqual(caught.exception.status_code, 403)

    def test_pending_or_denied_once_can_request_manual_review(self):
        for account in (
            {"account_status": "pending", "account_denied": 0},
            {"account_status": "denied", "account_denied": 2},
        ):
            self.assertTrue(self.manual(account)["manual_required"])

    def test_send_limit_returns_an_int(self):
        now = service.datetime.now(service.UTC)
        old = {
            "locked_until": None,
            "last_sent": now - service.timedelta(minutes=5),
            "failures": 2,
        }

        self.assertEqual(service._check_send_limits(old, now), 2)
        self.assertIs(type(service._check_send_limits(old, now)), int)


class StudidUserLimitTests(unittest.TestCase):
    def test_start_is_refused_before_calling_studid_for_a_verified_account(self):
        manager, _ = connection({"username": "u", "account_status": "open"})

        with (
            patch.object(service, "_school_identity", return_value=(SCHOOL, IDENTITY)),
            patch.object(service, "get_connection", return_value=manager),
            patch.object(service, "_studid_request") as request,
            self.assertRaises(HTTPException) as caught,
        ):
            service.start_studid(USER)

        self.assertEqual(caught.exception.status_code, 409)
        request.assert_not_called()

    def test_start_is_refused_while_a_manual_review_is_pending(self):
        manager, _ = connection({"username": "u", "account_status": "pending"})

        with (
            patch.object(service, "_school_identity", return_value=(SCHOOL, IDENTITY)),
            patch.object(service, "get_connection", return_value=manager),
            patch.object(service, "_pending_manual", return_value=True),
            patch.object(service, "_studid_request") as request,
            self.assertRaises(HTTPException) as caught,
        ):
            service.start_studid(USER)

        self.assertEqual(caught.exception.status_code, 409)
        request.assert_not_called()

    def test_one_student_cannot_use_up_the_shared_budget(self):
        limiter = rate_limit.KeyedLimiter(2, 600)

        service._limit_studid_user(limiter, 1)
        service._limit_studid_user(limiter, 1)
        service._limit_studid_user(limiter, 2)

        with self.assertRaises(HTTPException) as caught:
            service._limit_studid_user(limiter, 1)

        self.assertEqual(caught.exception.status_code, 429)
        self.assertIn("Retry-After", caught.exception.headers)


class ManualReasonTests(unittest.TestCase):
    def reason(self, row):
        manager, conn = connection(row)
        return service.manual_reason(conn, 1, "manual verification requested")

    def test_plain_reason_without_a_flag(self):
        self.assertEqual(self.reason(None), "manual verification requested")

    def test_flag_and_sso_roles_are_included(self):
        text = self.reason(
            {
                "email": "jane.doe@example.edu",
                "reasons": ["first.last-style name"],
                "affiliations": ["member"],
            }
        )

        self.assertIn("jane.doe@example.edu", text)
        self.assertIn("first.last-style name", text)
        self.assertIn("SSO roles: member", text)

    def test_missing_sso_is_stated(self):
        text = self.reason(
            {"email": "jane.doe@example.edu", "reasons": ["title prefix"], "affiliations": None}
        )

        self.assertIn("no SSO result", text)


if __name__ == "__main__":
    unittest.main()
