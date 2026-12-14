"""Diagnose Kite Connect login problems ("Invalid checksum", "Token is invalid or has expired").

Self-contained: copy this one file if that is all you need. Standard library only; the
official ``kiteconnect`` SDK is imported lazily and only for the optional live step.

This tool never logs in for you and never asks for a password or TOTP. You log in in your own
browser and paste the redirect URL back.

    python -m toolkit.kite_login_check --offline
    python -m toolkit.kite_login_check --redirect-url "https://example.com/?request_token=..."

Documented facts used (see SOURCES.md):
  * login URL:  https://kite.zerodha.com/connect/login?v=3&api_key=xxx
  * checksum:   SHA-256 of api_key + request_token + api_secret
  * request_token is one-time and lives only a few minutes
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import sys
import textwrap
from urllib.parse import parse_qs, quote, urlparse

LOGIN_URL = "https://kite.zerodha.com/connect/login?v=3&api_key={api_key}"

# Message fragments (lower-cased, backticks removed) -> (cause, fix). Only messages seen in
# Kite's own error responses / forum threads on kite.trade; see SOURCES.md.
KNOWN_ERRORS: list[tuple[str, str, str]] = [
    (
        "invalid checksum",
        "The checksum the server computed from your api_key, request_token and api_secret "
        "did not match the one you sent. Kite's docs define it as "
        "SHA-256(api_key + request_token + api_secret), so one of the three is not what the "
        "server expects.",
        "Check that api_key and api_secret belong to the SAME app, that the secret has no "
        "stray space/newline/quotes, and that the request_token comes from a login that used "
        "this api_key. If unsure, regenerate the secret on the developer console and update "
        "your config.",
    ),
    (
        "token is invalid or has expired",
        "The token sent to the server was not accepted. Per the docs, a request_token is "
        "one-time and lives only a few minutes; an access_token can expire or be invalidated "
        "(logout, natural expiry, or a login on another Kite instance).",
        "Start a fresh login, copy the new request_token and exchange it straight away, once. "
        "For an access_token, clear the stored session and log in again.",
    ),
]

GENERIC_TOKEN_EXCEPTION = (
    "TokenException (HTTP 403) indicates the expiry or invalidation of an authenticated "
    "session (logout, natural expiry, or login on another Kite instance).",
    "Clear the stored session and re-initiate the login flow.",
)

CHECKLIST = [
    "api_key and api_secret are from the same app on the Kite Connect developer console",
    "no spaces, newlines or quotes around the values in your env file / config",
    "the request_token is fresh (a few minutes at most) and used only once",
    "the request_token came from a login that used this api_key",
    "your code sends the SHA-256 checksum of api_key + request_token + api_secret",
]


def mask(value: str, keep: int = 2) -> str:
    """Mask a value for display, e.g. ``ab****yz``. Short values are fully hidden."""
    if len(value) <= keep * 2 + 2:
        return "*" * len(value)
    return f"{value[:keep]}{'*' * (len(value) - keep * 2)}{value[-keep:]}"


def check_value(name: str, value: str | None) -> list[str]:
    """Return a list of problems found in a credential-like string (never echoes the value)."""
    if value is None or value == "":
        return [f"{name} is not set or empty"]
    problems: list[str] = []
    if "\n" in value or "\r" in value:
        problems.append(f"{name} contains a newline")
    if value != value.strip():
        problems.append(f"{name} has leading or trailing whitespace")
    if re.search(r"\s", value.strip()):
        problems.append(f"{name} contains whitespace inside the value")
    if any(q in value for q in "\"'`"):
        problems.append(f"{name} contains a quote character")
    if value.strip().startswith(("<", "{", "[")) or value.strip().lower().startswith("your"):
        problems.append(f"{name} looks like a placeholder, not a real value")
    core = value.strip().strip("\"'`")
    if core and not re.fullmatch(r"[A-Za-z0-9]+", core):
        problems.append(f"{name} contains characters other than letters and digits")
    return problems


def login_url(api_key: str) -> str:
    return LOGIN_URL.format(api_key=quote(api_key.strip(), safe=""))


def parse_redirect(text: str) -> dict[str, str]:
    """Pull request_token (and status/action if present) out of a pasted URL or query string.

    Also accepts a bare token. Raises ValueError when no request_token is found.
    """
    text = text.strip().strip("\"'")
    if not text:
        raise ValueError("nothing was pasted")
    if "=" not in text and "/" not in text and " " not in text:
        return {"request_token": text}
    query = urlparse(text).query if "://" in text or "?" in text else text
    if "?" in query:
        query = query.split("?", 1)[1]
    params = {k: v[0] for k, v in parse_qs(query).items() if v}
    if "request_token" not in params:
        raise ValueError(
            "no request_token in the pasted text. Paste the full address from the browser's "
            "address bar after login."
        )
    return {k: params[k] for k in ("request_token", "status", "action") if k in params}


def compute_checksum(api_key: str, request_token: str, api_secret: str) -> str:
    """SHA-256 hex digest of api_key + request_token + api_secret (per the Kite docs)."""
    data = (api_key + request_token + api_secret).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def explain_error(error_type: str | None, message: str) -> tuple[str, str] | None:
    """Map a Kite error to (cause, fix). Returns None when the message is not recognised."""
    norm = message.replace("`", "").lower()
    for fragment, cause, fix in KNOWN_ERRORS:
        if fragment in norm:
            return cause, fix
    if error_type == "TokenException":
        return GENERIC_TOKEN_EXCEPTION
    return None



def _say(label: str, text: str) -> None:
    """Print 'label text' wrapped to the terminal width, continuation lines indented."""
    width = max(60, min(100, shutil.get_terminal_size((100, 24)).columns))
    pad = " " * len(label)
    print(textwrap.fill(text, width=width, initial_indent=label, subsequent_indent=pad,
                        break_on_hyphens=False))

def _live_exchange(api_key: str, request_token: str, api_secret: str) -> None:
    try:
        from kiteconnect import KiteConnect  # lazy: only needed for the live step
    except ImportError:
        print("The live step needs the official SDK: pip install kiteconnect")
        return
    try:
        KiteConnect(api_key=api_key).generate_session(request_token, api_secret=api_secret)
    except Exception as exc:  # SDK raises its own exception classes
        print(f"Live call failed: {type(exc).__name__}: {exc}")
        hint = explain_error(type(exc).__name__, str(exc))
        if hint:
            _say("  Likely cause: ", hint[0])
            _say("  What to do:   ", hint[1])
        else:
            print("  Not a message this tool knows. Work through the checklist:")
            for item in CHECKLIST:
                print(f"   - {item}")
        return
    print("Live call succeeded: the session was created. (The access token is not printed.)")
    print("Note: this used up the request_token. Log in again to get a new one for your own app.")


def run(args: argparse.Namespace) -> int:
    api_key = os.environ.get("KITE_API_KEY")
    api_secret = os.environ.get("KITE_API_SECRET")
    problems = check_value("KITE_API_KEY", api_key) + check_value("KITE_API_SECRET", api_secret)
    print(f"KITE_API_KEY    : {mask(api_key.strip()) if api_key else '(not set)'}")
    print(f"KITE_API_SECRET : {'(set, hidden)' if api_secret else '(not set)'}")
    for p in problems:
        print(f"  PROBLEM: {p}")
    if not api_key or not api_secret:
        return 1
    api_key, api_secret = api_key.strip(), api_secret.strip()
    print(f"\nLogin URL (open it in your browser):\n  {login_url(api_key)}\n")

    pasted = args.redirect_url
    if pasted is None and not args.offline_no_prompt:
        pasted = input("After login, paste the full redirect URL (Enter to skip): ")
    if not pasted:
        return 1 if problems else 0
    try:
        parts = parse_redirect(pasted)
    except ValueError as exc:
        print(f"PROBLEM: {exc}")
        return 1
    token = parts["request_token"]
    print(f"request_token : {mask(token)} (length {len(token)})")
    for key in ("status", "action"):
        if key in parts:
            print(f"{key:13} : {parts[key]}")
    if parts.get("status", "success") != "success":
        print("  PROBLEM: the redirect reports a status other than 'success'; login did not finish")
    problems += check_value("request_token", token)
    print(f"checksum prefix: {compute_checksum(api_key, token, api_secret)[:8]}...")
    print("  (SHA-256 of api_key + request_token + api_secret, as documented)")
    if args.offline:
        print("\n--offline: no network call made. Remember: the token lives only a few minutes.")
    else:
        print("\nExchanging the request_token with the official SDK...")
        _live_exchange(api_key, token, api_secret)
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m toolkit.kite_login_check",
        description="Diagnose Kite Connect login errors. Reads KITE_API_KEY and "
        "KITE_API_SECRET from the environment. Never logs in for you.",
    )
    parser.add_argument("--offline", action="store_true", help="checks only; no network call")
    parser.add_argument("--redirect-url", help="the full redirect URL (else you are prompted)")
    parser.add_argument("--explain", metavar="MESSAGE", help="explain an error message and exit")
    parser.add_argument("--no-prompt", dest="offline_no_prompt", action="store_true",
                        help="never prompt for input")
    args = parser.parse_args(argv)
    if args.explain:
        hint = explain_error(None, args.explain)
        if hint:
            _say("Likely cause: ", hint[0])
            _say("What to do:   ", hint[1])
        else:
            print(f"Unknown message: {args.explain!r}. Checklist:")
            for item in CHECKLIST:
                print(f" - {item}")
        return 0
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
