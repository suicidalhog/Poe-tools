"""Official GGG OAuth2 login (Authorization Code + PKCE, public client).

Everything here is built strictly from GGG's own developer reference,
fetched live while writing this (not recalled from training data, since
this touches real account credentials and terms of service):
https://www.pathofexile.com/developer/docs and
https://www.pathofexile.com/developer/docs/authorization

Key facts this module relies on, as documented there:

- Public clients (a desktop app like this one) must use the
  Authorization Code grant **with PKCE** and do **not** use a
  ``client_secret`` at all -- only ``client_id`` plus the PKCE
  ``code_verifier``/``code_challenge`` pair.
- The redirect URI for a public client must be a **local** address,
  e.g. ``http://127.0.0.1:8080/callback``. There is no way around
  running a small local HTTP server to catch that redirect.
- Scopes used here: ``account:stashes`` (view stash tabs/items) and
  ``account:characters`` (view characters/items); ``account:profile``
  is requested too since it's needed to identify which account is
  logged in.
- Token lifetimes for a public client: access token ~10h, refresh
  token ~7d. A refresh token is single-use -- the old one is
  immediately invalidated the moment it's exchanged for a new pair,
  so ``store_token`` always overwrites the previous row rather than
  keeping history.
- Every request must send a ``User-Agent`` of the exact documented
  shape: ``OAuth {client_id}/{version} (contact: {contact}) ...``.
- GGG's terms (confirmed on the same pages) require a visible
  "This product isn't affiliated with or endorsed by Grinding Gear
  Games in any way" disclaimer on any app using this API, forbid any
  automation the user didn't directly trigger (no timers/schedules --
  every sync in this app is a manual, user-clicked action), and
  forbid commercial use. This module performs login only; it is the
  GUI layer's job to show that disclaimer and to never call the sync
  functions this enables except on an explicit button press.

**Credential handling**: the client_id the user registered, and the
access/refresh tokens obtained here, are account-credential-equivalent.
They are stored ONLY in the user's local SQLite database (same file as
everything else this app stores locally) -- never logged, never
written anywhere this project's tooling would commit or upload.
"""
from __future__ import annotations

import base64
import hashlib
import json
import secrets
import sqlite3
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Callable

AUTHORIZE_URL = "https://www.pathofexile.com/oauth/authorize"
TOKEN_URL = "https://www.pathofexile.com/oauth/token"
DEFAULT_SCOPES = ("account:profile", "account:stashes", "account:characters")
APP_VERSION = "0.4"

_CALLBACK_HTML = (
    "<!doctype html><html><head><meta charset=\"utf-8\">"
    "<title>Standard Inventory Auditor</title></head>"
    "<body style=\"font-family: sans-serif; text-align: center; margin-top: 4em;\">"
    "<h2>Login conclu\u00eddo.</h2>"
    "<p>Pode fechar esta aba e voltar para o Standard Inventory Auditor.</p>"
    "</body></html>"
)


# ---------------------------------------------------------------------------
# PKCE
# ---------------------------------------------------------------------------

def generate_code_verifier() -> str:
    """A high-entropy random string, base64url-encoded with no padding."""
    return base64.urlsafe_b64encode(secrets.token_bytes(64)).rstrip(b"=").decode("ascii")


def code_challenge_from_verifier(verifier: str) -> str:
    """S256 code_challenge -- the only method public clients should use."""
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


# ---------------------------------------------------------------------------
# Authorization URL
# ---------------------------------------------------------------------------

def build_authorization_url(
    *, client_id: str, redirect_uri: str, state: str, code_challenge: str,
    scopes: tuple[str, ...] = DEFAULT_SCOPES,
) -> str:
    params = {
        "client_id": client_id,
        "response_type": "code",
        "scope": " ".join(scopes),
        "state": state,
        "redirect_uri": redirect_uri,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    return f"{AUTHORIZE_URL}?{urllib.parse.urlencode(params)}"


def build_user_agent(client_id: str, contact: str, *, version: str = APP_VERSION) -> str:
    """GGG's documented required shape: ``OAuth {clientId}/{version} (contact: {contact}) ...``."""
    return (
        f"OAuth {client_id}/{version} (contact: {contact}) "
        f"Standard-Inventory-Auditor/{version} (+https://github.com/suicidalhog/Poe-tools)"
    )


# ---------------------------------------------------------------------------
# Local loopback callback server
# ---------------------------------------------------------------------------

class _OAuthCallbackHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 (stdlib method name)
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)
        self.server.callback_params = {key: values[0] for key, values in params.items()}  # type: ignore[attr-defined]
        body = _CALLBACK_HTML.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        pass  # never spam stderr with raw request logs (may contain the code/state)


def wait_for_authorization_code(
    *, port: int, host: str = "127.0.0.1", timeout_seconds: int = 300,
) -> dict:
    """Start a one-shot local server, block for exactly one GET request, return its query params.

    Meant to be called on a background thread while the main thread opens
    the system browser to the authorization URL built above.
    """
    server = HTTPServer((host, port), _OAuthCallbackHandler)
    server.callback_params = None  # type: ignore[attr-defined]
    server.timeout = timeout_seconds
    try:
        server.handle_request()
    finally:
        server.server_close()
    if server.callback_params is None:  # type: ignore[attr-defined]
        raise TimeoutError(
            f"Nenhum retorno de login recebido em {timeout_seconds}s "
            "-- o navegador foi fechado antes de concluir o login, ou o login foi cancelado?"
        )
    return server.callback_params  # type: ignore[attr-defined]


# ---------------------------------------------------------------------------
# Token exchange / refresh
# ---------------------------------------------------------------------------

def _http_post_form(url: str, data: dict, *, user_agent: str) -> dict:
    encoded = urllib.parse.urlencode(data).encode("ascii")
    request = urllib.request.Request(
        url, data=encoded, method="POST",
        headers={
            "User-Agent": user_agent,
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def exchange_code_for_token(
    *, client_id: str, code: str, redirect_uri: str, code_verifier: str, contact: str,
    fetch_fn: Callable[[str, dict, str], dict] | None = None,
) -> dict:
    if fetch_fn is None:
        fetch_fn = _http_post_form
    data = {
        "client_id": client_id,
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri,
        "code_verifier": code_verifier,
    }
    return fetch_fn(TOKEN_URL, data, build_user_agent(client_id, contact))


def refresh_access_token(
    *, client_id: str, refresh_token: str, contact: str,
    fetch_fn: Callable[[str, dict, str], dict] | None = None,
) -> dict:
    if fetch_fn is None:
        fetch_fn = _http_post_form
    data = {
        "client_id": client_id,
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
    }
    return fetch_fn(TOKEN_URL, data, build_user_agent(client_id, contact))


# ---------------------------------------------------------------------------
# Local token storage
# ---------------------------------------------------------------------------

def ensure_oauth_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS ggg_oauth_tokens (
            client_id TEXT PRIMARY KEY,
            account_name TEXT,
            access_token TEXT NOT NULL,
            refresh_token TEXT,
            token_type TEXT,
            scope TEXT,
            expires_at TEXT,
            obtained_at TEXT NOT NULL
        )
        """
    )
    conn.commit()


def store_token(conn: sqlite3.Connection, *, client_id: str, token_response: dict) -> None:
    ensure_oauth_table(conn)
    expires_in = token_response.get("expires_in")
    expires_at = None
    if isinstance(expires_in, (int, float)):
        expires_at = (datetime.now(timezone.utc) + timedelta(seconds=float(expires_in))).isoformat()
    conn.execute(
        """
        INSERT INTO ggg_oauth_tokens
            (client_id, access_token, refresh_token, token_type, scope, expires_at, obtained_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(client_id) DO UPDATE SET
            access_token=excluded.access_token,
            refresh_token=excluded.refresh_token,
            token_type=excluded.token_type,
            scope=excluded.scope,
            expires_at=excluded.expires_at,
            obtained_at=excluded.obtained_at
        """,
        (
            client_id, token_response.get("access_token"), token_response.get("refresh_token"),
            token_response.get("token_type"), token_response.get("scope"), expires_at,
            datetime.now(timezone.utc).isoformat(),
        ),
    )
    conn.commit()


def load_token(conn: sqlite3.Connection, client_id: str) -> dict | None:
    ensure_oauth_table(conn)
    row = conn.execute(
        "SELECT * FROM ggg_oauth_tokens WHERE client_id=?", (client_id,)
    ).fetchone()
    return dict(row) if row else None


def ensure_app_config_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS ggg_app_config (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            client_id TEXT NOT NULL,
            contact TEXT NOT NULL
        )
        """
    )
    conn.commit()


def save_app_config(conn: sqlite3.Connection, *, client_id: str, contact: str) -> None:
    """Remember the user's own registered client_id + contact email locally.

    Needed on every request (the User-Agent header format requires both),
    so the GUI only has to ask for these once instead of on every sync.
    Single row by design -- this app talks to one PoE account/app
    registration at a time.
    """
    ensure_app_config_table(conn)
    conn.execute(
        """
        INSERT INTO ggg_app_config (id, client_id, contact) VALUES (1, ?, ?)
        ON CONFLICT(id) DO UPDATE SET client_id=excluded.client_id, contact=excluded.contact
        """,
        (client_id, contact),
    )
    conn.commit()


def load_app_config(conn: sqlite3.Connection) -> dict | None:
    ensure_app_config_table(conn)
    row = conn.execute("SELECT client_id, contact FROM ggg_app_config WHERE id=1").fetchone()
    return dict(row) if row else None


def forget_token(conn: sqlite3.Connection, client_id: str) -> None:
    """Log out locally: delete the stored token row for this client_id."""
    ensure_oauth_table(conn)
    conn.execute("DELETE FROM ggg_oauth_tokens WHERE client_id=?", (client_id,))
    conn.commit()


def get_valid_access_token(
    conn: sqlite3.Connection, *, client_id: str, contact: str,
    fetch_fn: Callable[[str, dict, str], dict] | None = None,
    leeway_seconds: int = 60,
) -> str:
    """Return a currently-valid access token, refreshing it first if needed.

    Raises ``LookupError`` if there is no stored login for this
    ``client_id`` yet, or if the access token is expired and there is no
    refresh token to use (both mean: the user needs to log in again).
    """
    token = load_token(conn, client_id)
    if token is None:
        raise LookupError(
            "Nenhum login feito ainda para este client_id -- use \"Conectar conta PoE\" primeiro."
        )
    expires_at = None
    if token.get("expires_at"):
        expires_at = datetime.fromisoformat(token["expires_at"])
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at is None or datetime.now(timezone.utc) < expires_at - timedelta(seconds=leeway_seconds):
        return token["access_token"]
    if not token.get("refresh_token"):
        raise LookupError("Token expirado e sem refresh token salvo -- é necessário fazer login novamente.")
    response = refresh_access_token(
        client_id=client_id, refresh_token=token["refresh_token"], contact=contact, fetch_fn=fetch_fn,
    )
    store_token(conn, client_id=client_id, token_response=response)
    return response["access_token"]


# ---------------------------------------------------------------------------
# End-to-end interactive login (used by the GUI)
# ---------------------------------------------------------------------------

def perform_login(
    *, client_id: str, contact: str, redirect_port: int = 8080,
    scopes: tuple[str, ...] = DEFAULT_SCOPES, timeout_seconds: int = 300,
    open_browser_fn: Callable[[str], object] | None = None,
    wait_fn: Callable[..., dict] | None = None,
    fetch_fn: Callable[[str, dict, str], dict] | None = None,
) -> dict:
    """Run one full interactive login: open the browser, catch the redirect, exchange the code.

    Returns the raw token response dict (``access_token``, ``refresh_token``,
    ``expires_in``, ...) -- the caller is responsible for persisting it with
    ``store_token``, since this function doesn't take a ``conn`` (it only
    knows how to talk to GGG, not how this app stores things).
    """
    open_browser_fn = open_browser_fn or webbrowser.open
    wait_fn = wait_fn or wait_for_authorization_code
    redirect_uri = f"http://127.0.0.1:{redirect_port}/callback"
    verifier = generate_code_verifier()
    challenge = code_challenge_from_verifier(verifier)
    state = secrets.token_urlsafe(16)
    auth_url = build_authorization_url(
        client_id=client_id, redirect_uri=redirect_uri, state=state,
        code_challenge=challenge, scopes=scopes,
    )

    outcome: dict = {}

    def _wait() -> None:
        try:
            outcome["params"] = wait_fn(port=redirect_port, timeout_seconds=timeout_seconds)
        except Exception as exc:  # noqa: BLE001 -- surfaced to the main thread below
            outcome["error"] = exc

    server_thread = threading.Thread(target=_wait, daemon=True)
    server_thread.start()
    time.sleep(0.2)  # give the server a brief moment to bind before opening the browser
    open_browser_fn(auth_url)
    server_thread.join(timeout_seconds + 5)

    if "error" in outcome:
        raise outcome["error"]
    if "params" not in outcome:
        raise TimeoutError(f"Login não concluído em {timeout_seconds}s.")

    params = outcome["params"]
    if "error" in params:
        raise RuntimeError(
            "Login recusado: " + params.get("error_description", params["error"])
        )
    if params.get("state") != state:
        raise RuntimeError(
            "O 'state' da resposta de login não corresponde ao esperado -- "
            "login abortado por segurança (possível resposta forjada)."
        )
    code = params.get("code")
    if not code:
        raise RuntimeError("Resposta de login sem 'code' -- login incompleto.")

    return exchange_code_for_token(
        client_id=client_id, code=code, redirect_uri=redirect_uri,
        code_verifier=verifier, contact=contact, fetch_fn=fetch_fn,
    )


def login_and_store(conn: sqlite3.Connection, *, client_id: str, contact: str, **kwargs) -> dict:
    """``perform_login`` plus persisting the result -- the entry point the GUI calls."""
    token_response = perform_login(client_id=client_id, contact=contact, **kwargs)
    store_token(conn, client_id=client_id, token_response=token_response)
    return token_response
