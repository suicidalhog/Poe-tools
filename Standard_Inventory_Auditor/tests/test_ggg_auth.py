import base64
import hashlib
import tempfile
import threading
import time
import unittest
import urllib.parse
import urllib.request
from pathlib import Path
from unittest import mock

from core import connect_database
import ggg_auth


class PkceTests(unittest.TestCase):
    def test_verifier_is_url_safe_and_unpadded(self):
        verifier = ggg_auth.generate_code_verifier()
        self.assertNotIn("=", verifier)
        self.assertNotIn("+", verifier)
        self.assertNotIn("/", verifier)

    def test_two_verifiers_are_different(self):
        self.assertNotEqual(ggg_auth.generate_code_verifier(), ggg_auth.generate_code_verifier())

    def test_challenge_is_the_documented_s256_transform(self):
        verifier = "abc123"
        expected = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        self.assertEqual(ggg_auth.code_challenge_from_verifier(verifier), expected)


class AuthorizationUrlTests(unittest.TestCase):
    def test_includes_required_pkce_and_oauth_params(self):
        url = ggg_auth.build_authorization_url(
            client_id="my-app", redirect_uri="http://127.0.0.1:8080/callback",
            state="xyz", code_challenge="chal123",
        )
        parsed = urllib.parse.urlparse(url)
        self.assertEqual(parsed.scheme + "://" + parsed.netloc + parsed.path, ggg_auth.AUTHORIZE_URL)
        params = urllib.parse.parse_qs(parsed.query)
        self.assertEqual(params["client_id"], ["my-app"])
        self.assertEqual(params["response_type"], ["code"])
        self.assertEqual(params["redirect_uri"], ["http://127.0.0.1:8080/callback"])
        self.assertEqual(params["state"], ["xyz"])
        self.assertEqual(params["code_challenge"], ["chal123"])
        self.assertEqual(params["code_challenge_method"], ["S256"])
        self.assertEqual(
            set(params["scope"][0].split(" ")),
            {"account:profile", "account:stashes", "account:characters"},
        )


class UserAgentTests(unittest.TestCase):
    def test_matches_documented_format(self):
        agent = ggg_auth.build_user_agent("my-app", "me@example.com", version="1.0")
        self.assertTrue(agent.startswith("OAuth my-app/1.0 (contact: me@example.com)"))


class CallbackServerTests(unittest.TestCase):
    def test_captures_code_and_state_from_a_real_request(self):
        port = 18080
        result = {}

        def _wait():
            result["params"] = ggg_auth.wait_for_authorization_code(port=port, timeout_seconds=5)

        thread = threading.Thread(target=_wait)
        thread.start()
        time.sleep(0.3)
        urllib.request.urlopen(f"http://127.0.0.1:{port}/callback?code=abc&state=xyz", timeout=5)
        thread.join(timeout=5)
        self.assertEqual(result["params"], {"code": "abc", "state": "xyz"})

    def test_times_out_when_nothing_ever_arrives(self):
        with self.assertRaises(TimeoutError):
            ggg_auth.wait_for_authorization_code(port=18081, timeout_seconds=1)


class TokenStorageTests(unittest.TestCase):
    def test_store_and_load_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            ggg_auth.store_token(
                conn, client_id="app1",
                token_response={
                    "access_token": "acc1", "refresh_token": "ref1",
                    "token_type": "bearer", "scope": "account:profile", "expires_in": 36000,
                },
            )
            token = ggg_auth.load_token(conn, "app1")
            self.assertEqual(token["access_token"], "acc1")
            self.assertEqual(token["refresh_token"], "ref1")
            self.assertIsNotNone(token["expires_at"])
            conn.close()

    def test_second_store_overwrites_not_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            ggg_auth.store_token(conn, client_id="app1", token_response={"access_token": "old", "expires_in": 100})
            ggg_auth.store_token(conn, client_id="app1", token_response={"access_token": "new", "expires_in": 100})
            self.assertEqual(
                conn.execute("SELECT COUNT(*) FROM ggg_oauth_tokens").fetchone()[0], 1,
            )
            self.assertEqual(ggg_auth.load_token(conn, "app1")["access_token"], "new")
            conn.close()

    def test_load_missing_client_id_is_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            self.assertIsNone(ggg_auth.load_token(conn, "nope"))
            conn.close()

    def test_forget_token_removes_the_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            ggg_auth.store_token(conn, client_id="app1", token_response={"access_token": "acc1", "expires_in": 100})
            ggg_auth.forget_token(conn, "app1")
            self.assertIsNone(ggg_auth.load_token(conn, "app1"))
            conn.close()


class AppConfigTests(unittest.TestCase):
    def test_save_and_load_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            ggg_auth.save_app_config(conn, client_id="my-app", contact="me@example.com")
            config = ggg_auth.load_app_config(conn)
            self.assertEqual(config, {"client_id": "my-app", "contact": "me@example.com"})
            conn.close()

    def test_second_save_overwrites_the_single_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            ggg_auth.save_app_config(conn, client_id="app1", contact="a@example.com")
            ggg_auth.save_app_config(conn, client_id="app2", contact="b@example.com")
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM ggg_app_config").fetchone()[0], 1)
            self.assertEqual(ggg_auth.load_app_config(conn)["client_id"], "app2")
            conn.close()

    def test_load_with_nothing_saved_is_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            self.assertIsNone(ggg_auth.load_app_config(conn))
            conn.close()


class GetValidAccessTokenTests(unittest.TestCase):
    def test_no_login_yet_raises_lookup_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            with self.assertRaises(LookupError):
                ggg_auth.get_valid_access_token(conn, client_id="app1", contact="me@example.com")
            conn.close()

    def test_unexpired_token_is_returned_without_refreshing(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            ggg_auth.store_token(
                conn, client_id="app1",
                token_response={"access_token": "still-good", "refresh_token": "ref1", "expires_in": 36000},
            )
            calls = []

            def fetch(url, data, user_agent):
                calls.append(url)
                raise AssertionError("should not be called")

            token = ggg_auth.get_valid_access_token(conn, client_id="app1", contact="me@example.com", fetch_fn=fetch)
            self.assertEqual(token, "still-good")
            self.assertEqual(calls, [])
            conn.close()

    def test_expired_token_is_refreshed_and_restored(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            ggg_auth.store_token(
                conn, client_id="app1",
                token_response={"access_token": "old", "refresh_token": "ref1", "expires_in": -10},
            )

            def fetch(url, data, user_agent):
                self.assertEqual(url, ggg_auth.TOKEN_URL)
                self.assertEqual(data["grant_type"], "refresh_token")
                self.assertEqual(data["refresh_token"], "ref1")
                return {"access_token": "new", "refresh_token": "ref2", "expires_in": 36000}

            token = ggg_auth.get_valid_access_token(conn, client_id="app1", contact="me@example.com", fetch_fn=fetch)
            self.assertEqual(token, "new")
            self.assertEqual(ggg_auth.load_token(conn, "app1")["refresh_token"], "ref2")
            conn.close()

    def test_expired_token_with_no_refresh_token_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            ggg_auth.store_token(
                conn, client_id="app1", token_response={"access_token": "old", "expires_in": -10},
            )
            with self.assertRaises(LookupError):
                ggg_auth.get_valid_access_token(conn, client_id="app1", contact="me@example.com")
            conn.close()


class PerformLoginTests(unittest.TestCase):
    """Exercises the full orchestration with fake browser/wait/fetch -- no real network or browser."""

    def test_happy_path_returns_token_response(self):
        opened_urls = []

        def fake_open_browser(url):
            opened_urls.append(url)
            return True

        def fake_wait(*, port, timeout_seconds):
            # Simulate GGG redirecting back with the matching state -- fixed
            # via the secrets.token_urlsafe patch below, so this doesn't race
            # the main thread's open_browser_fn call (unlike the real local
            # server, this fake returns immediately).
            return {"code": "the-code", "state": "fixed-state"}

        captured_exchange = {}

        def fake_fetch(url, data, user_agent):
            captured_exchange["data"] = data
            captured_exchange["user_agent"] = user_agent
            return {"access_token": "tok", "refresh_token": "ref", "expires_in": 36000}

        with mock.patch("ggg_auth.secrets.token_urlsafe", return_value="fixed-state"):
            response = ggg_auth.perform_login(
                client_id="my-app", contact="me@example.com", redirect_port=18090,
                open_browser_fn=fake_open_browser, wait_fn=fake_wait, fetch_fn=fake_fetch,
            )
        self.assertEqual(response["access_token"], "tok")
        self.assertEqual(captured_exchange["data"]["code"], "the-code")
        self.assertEqual(captured_exchange["data"]["grant_type"], "authorization_code")
        self.assertIn("my-app", captured_exchange["user_agent"])
        self.assertEqual(len(opened_urls), 1)

    def test_mismatched_state_aborts_without_exchanging_code(self):
        def fake_wait(*, port, timeout_seconds):
            return {"code": "the-code", "state": "wrong-state"}

        def fake_fetch(url, data, user_agent):
            raise AssertionError("must never exchange a code after a state mismatch")

        with self.assertRaises(RuntimeError):
            ggg_auth.perform_login(
                client_id="my-app", contact="me@example.com",
                open_browser_fn=lambda url: None, wait_fn=fake_wait, fetch_fn=fake_fetch,
            )

    def test_ggg_error_response_is_raised_plainly(self):
        def fake_wait(*, port, timeout_seconds):
            return {"error": "access_denied", "error_description": "O usuário recusou o acesso.", "state": "s"}

        with self.assertRaises(RuntimeError):
            ggg_auth.perform_login(
                client_id="my-app", contact="me@example.com",
                open_browser_fn=lambda url: None, wait_fn=fake_wait,
            )


if __name__ == "__main__":
    unittest.main()
