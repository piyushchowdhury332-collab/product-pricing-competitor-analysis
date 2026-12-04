import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import portal_auth


class PortalAuthTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "portal-test.db"
        self.db_patch = patch.object(portal_auth, "DB_PATH", self.database_path)
        self.db_patch.start()
        portal_auth.init_db()

    def tearDown(self):
        self.db_patch.stop()
        self.temp_dir.cleanup()

    def create_user(self):
        success, message = portal_auth.register_user(
            "Test_User",
            "test.user@example.com",
            "StrongPass123",
        )
        self.assertTrue(success, message)
        return portal_auth.authenticate_user("test_user", "StrongPass123")

    def test_registration_and_password_verification(self):
        user = self.create_user()
        self.assertIsNotNone(user)
        self.assertEqual(user["username"], "Test_User")
        self.assertIsNone(
            portal_auth.authenticate_user("Test_User", "WrongPassword")
        )

        with portal_auth.connect() as conn:
            stored = conn.execute(
                "SELECT password_hash, salt FROM users WHERE id = ?",
                (user["id"],),
            ).fetchone()

        self.assertNotEqual(stored["password_hash"], "StrongPass123")
        self.assertTrue(stored["salt"])

    def test_registration_validation_and_duplicate_account(self):
        ok, _ = portal_auth.register_user("ab", "person@example.com", "StrongPass123")
        self.assertFalse(ok)

        ok, _ = portal_auth.register_user("Valid_User", "not-an-email", "StrongPass123")
        self.assertFalse(ok)

        ok, _ = portal_auth.register_user("Valid_User", "person@example.com", "short")
        self.assertFalse(ok)

        self.create_user()
        ok, _ = portal_auth.register_user(
            "Another_User",
            "TEST.USER@example.com",
            "StrongPass123",
        )
        self.assertFalse(ok)

        # Username lookup is case-insensitive, so registration must be too.
        ok, _ = portal_auth.register_user(
            "test_user",
            "different@example.com",
            "StrongPass123",
        )
        self.assertFalse(ok)

    def test_session_must_exist_in_database(self):
        user = self.create_user()
        session_id = portal_auth.start_session(user["id"])
        session_state = {
            "user_id": user["id"],
            "username": user["username"],
            "session_id": session_id,
        }

        with patch.object(portal_auth.st, "session_state", session_state):
            self.assertTrue(portal_auth.is_authenticated())

            portal_auth.end_session(session_id)
            self.assertFalse(portal_auth.is_authenticated())
            self.assertNotIn("user_id", session_state)

    def test_session_expires_after_maximum_lifetime(self):
        user = self.create_user()
        session_id = portal_auth.start_session(user["id"])
        expired_at = (
            datetime.now(timezone.utc) - timedelta(hours=13)
        ).isoformat(timespec="seconds")
        with portal_auth.connect() as conn:
            conn.execute(
                "UPDATE sessions SET created_at = ? WHERE session_id = ?",
                (expired_at, session_id),
            )
        self.assertFalse(portal_auth.touch_session(session_id))

        session_state = {
            "user_id": user["id"],
            "username": user["username"],
            "session_id": session_id,
        }
        expired_at = (
            datetime.now(timezone.utc) - timedelta(hours=13)
        ).isoformat(timespec="seconds")

        with portal_auth.connect() as conn:
            conn.execute(
                "UPDATE sessions SET created_at = ? WHERE session_id = ?",
                (expired_at, session_id),
            )

        with patch.object(portal_auth.st, "session_state", session_state):
            self.assertFalse(portal_auth.is_authenticated())
            self.assertNotIn("user_id", session_state)

    def test_visit_and_session_metrics(self):
        user = self.create_user()
        first_session = portal_auth.start_session(user["id"])
        second_session = portal_auth.start_session(user["id"])

        stats = portal_auth.get_stats()
        self.assertEqual(stats["registered_users"], 1)
        self.assertEqual(stats["unique_visitors"], 1)
        self.assertEqual(stats["portal_visits"], 2)
        self.assertEqual(stats["active_sessions"], 2)
        self.assertEqual(stats["visits_today"], 2)
        self.assertEqual(stats["visits_last_7_days"], 2)

        portal_auth.end_session(first_session)
        stats = portal_auth.get_stats()
        self.assertEqual(stats["active_sessions"], 1)
        self.assertEqual(stats["portal_visits"], 2)

        portal_auth.end_session(second_session)
        self.assertEqual(portal_auth.get_stats()["active_sessions"], 0)


if __name__ == "__main__":
    unittest.main()
