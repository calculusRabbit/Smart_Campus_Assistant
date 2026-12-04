import unittest
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from services import auth_service, rate_limit


class FakeLogin:
    def __init__(self, username, password):
        self.username = username
        self.password = MagicMock()
        self.password.get_secret_value.return_value = password


def row(**changes):
    return {
        "username": "student_1",
        "hashed_password": "hash:pw",
        "deleted_timestamp": None,
        "self_deactivated": False,
        "student_id": 1,
        "first_name": "A",
        "last_names": "B",
        "account_status": "open",
    } | changes


def fake_verify(password, stored):
    return stored == "hash:" + password


class LoginTests(unittest.TestCase):
    def setUp(self):
        rate_limit.LOGIN_FAILURES._hits.clear()

    def login(self, password, *rows):
        conn = MagicMock()
        conn.execute.return_value.fetchone.side_effect = list(rows)
        manager = MagicMock()
        manager.__enter__.return_value = conn
        manager.__exit__.return_value = False

        with (
            patch.object(auth_service, "get_connection", return_value=manager),
            patch.object(auth_service, "verify_password", side_effect=fake_verify),
            patch.object(auth_service, "create_session", return_value=("token", "refresh")),
            patch.object(auth_service, "public_user", return_value={"id": 1}),
        ):
            result = auth_service.AuthService().login(FakeLogin("A_user", password))

        return result, conn

    def test_password_is_checked_before_the_row_lock(self):
        result, conn = self.login("pw", row(), row())
        sql = [call.args[0] for call in conn.execute.call_args_list]

        self.assertEqual(result["access_token"], "token")
        self.assertNotIn("FOR UPDATE", sql[0])
        self.assertIn("FOR UPDATE OF u, s", sql[1])

    def test_wrong_password_never_locks_and_is_counted(self):
        with self.assertRaises(HTTPException) as caught:
            self.login("nope", row())

        self.assertEqual(caught.exception.status_code, 401)
        self.assertEqual(len(rate_limit.LOGIN_FAILURES._hits["a_user"]), 1)

    def test_unknown_email_gets_the_same_error(self):
        with self.assertRaises(HTTPException) as caught:
            self.login("pw", None)

        self.assertEqual(caught.exception.status_code, 401)

    def test_account_is_rate_limited_after_ten_failures(self):
        for _ in range(10):
            rate_limit.LOGIN_FAILURES.hit("a_user")

        with self.assertRaises(HTTPException) as caught:
            self.login("pw", row(), row())

        self.assertEqual(caught.exception.status_code, 429)
        self.assertIn("Retry-After", caught.exception.headers)

    def test_deleted_account_restores_inside_thirty_days_only(self):
        recent = datetime.now(UTC) - timedelta(days=5)
        old = datetime.now(UTC) - timedelta(days=31)

        result, conn = self.login("pw", row(), row(deleted_timestamp=recent, self_deactivated=True))
        self.assertEqual(result["access_token"], "token")
        self.assertTrue(
            any("deleted_timestamp = NULL" in c.args[0] for c in conn.execute.call_args_list)
        )

        with self.assertRaises(HTTPException) as caught:
            self.login("pw", row(), row(deleted_timestamp=old, self_deactivated=True))

        self.assertEqual(caught.exception.status_code, 403)

    def test_admin_deleted_and_closed_accounts_are_refused(self):
        for second in (
            row(deleted_timestamp=datetime.now(UTC), self_deactivated=False),
            row(account_status="closed"),
        ):
            with self.assertRaises(HTTPException) as caught:
                self.login("pw", row(), second)

            self.assertEqual(caught.exception.status_code, 403)

    def test_password_changed_between_the_two_reads(self):
        with self.assertRaises(HTTPException) as caught:
            self.login("pw", row(), row(hashed_password="hash:other"))

        self.assertEqual(caught.exception.status_code, 401)


class LimiterTests(unittest.TestCase):
    def test_keyed_limiter(self):
        limiter = rate_limit.KeyedLimiter(2, 60)

        self.assertEqual([limiter.reserve("a"), limiter.reserve("a")], [0, 0])
        self.assertGreater(limiter.reserve("a"), 0)
        self.assertEqual(limiter.reserve("b"), 0)

    def test_dependency_returns_429_with_retry_after(self):
        dependency = rate_limit.limit_per_client(rate_limit.KeyedLimiter(1, 60), "slow")
        request = SimpleNamespace(client=SimpleNamespace(host="9.9.9.9"))

        dependency(request)

        with self.assertRaises(HTTPException) as caught:
            dependency(request)

        self.assertEqual(caught.exception.status_code, 429)
        self.assertEqual(caught.exception.detail, "slow")

    def test_memory_is_bounded(self):
        limiter = rate_limit.KeyedLimiter(1, 0, max_keys=5)

        for index in range(20):
            limiter.hit(str(index))

        self.assertLessEqual(len(limiter._hits), 6)


if __name__ == "__main__":
    unittest.main()
