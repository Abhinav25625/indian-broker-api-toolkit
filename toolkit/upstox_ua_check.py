"""Show which User-Agent your Python HTTP client really sends, and the Upstox-staff fix for 1010.

Standard library only (``requests`` is used only if it is installed). It starts a tiny echo
server on 127.0.0.1, calls it, and prints the User-Agent header the server received. It never
calls Upstox or any other outside host and never needs, reads or prints an access token.

    python -m toolkit.upstox_ua_check            # echo test + the fix, with the sources
    python -m toolkit.upstox_ua_check --demo     # short, screen-recordable run (fits 100 columns)
    python -m toolkit.upstox_ua_check --snippet urllib     # only the fix, for urllib or requests

Why: api.upstox.com sits behind Cloudflare. An Upstox developer answered on the official
community that "Cloudflare error 1010 (browser_signature_banned) isn't a block on your account
or token. It's triggered by how the request looks: Python urllib's default User-Agent
(Python-urllib/3.x) gets blocked", and told users to send a descriptive User-Agent (see
SOURCES.md). The same staff posts name the ``requests`` library and the official Upstox Python
SDK as working. Nothing official was found about the default ``requests`` User-Agent, so this
tool only reports what it sends and does not say whether Upstox blocks it.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import textwrap
import threading
import urllib.request
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

FIX_UA = "MyApp/1.0"   # staff example; any descriptive "name/version" of your own app
STAFF_BLOCKED_PREFIX = "Python-urllib/"

SNIPPET_URLLIB = '''\
import urllib.request

req = urllib.request.Request(url, headers={
    "Accept": "application/json",
    "Authorization": "Bearer YOUR_ACCESS_TOKEN",   # dummy: put your own token here
    "User-Agent": "MyApp/1.0",                     # the fix: a descriptive User-Agent
})
with urllib.request.urlopen(req) as resp:
    data = resp.read()
'''

SNIPPET_REQUESTS = '''\
import requests

resp = requests.get(url, headers={
    "Accept": "application/json",
    "Authorization": "Bearer YOUR_ACCESS_TOKEN",   # dummy: put your own token here
    "User-Agent": "MyApp/1.0",                     # same fix, explicit and safe
})
'''

SOURCES = (
    "https://community.upstox.com/t/18023  (staff reply, 19 Oct 2026)",
    "https://community.upstox.com/t/18287  (staff reply, 27 Oct 2026, with the urllib snippet)",
    "https://community.upstox.com/t/18464  (staff reply, 5 Nov 2026)",
)


class _Echo(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 (http.server naming)
        body = json.dumps({"user_agent": self.headers.get("User-Agent")}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: Any) -> None:  # keep the terminal clean
        pass


@contextmanager
def echo_server():
    """Run the echo server on 127.0.0.1 (random free port); yield its URL."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Echo)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _check_local(url: str) -> None:
    if not url.startswith("http://127.0.0.1:"):
        raise ValueError("this tool only talks to its own 127.0.0.1 echo server")


def ua_via_urllib(url: str, headers: dict[str, str] | None = None) -> str | None:
    """User-Agent the server saw for a urllib call (default headers unless ``headers`` is given)."""
    _check_local(url)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # ignore env proxies
    req = urllib.request.Request(url, headers=headers or {})
    with opener.open(req, timeout=10) as resp:
        return json.load(resp)["user_agent"]


def ua_via_requests(url: str, headers: dict[str, str] | None = None) -> str | None:
    """Same for ``requests``; returns the string "(requests not installed)" if it is missing."""
    _check_local(url)
    try:
        import requests
    except ImportError:
        return "(requests not installed)"
    with requests.Session() as s:
        s.trust_env = False   # ignore env proxies
        return s.get(url, headers=headers, timeout=10).json()["user_agent"]


def observe(url: str) -> list[tuple[str, str | None]]:
    """Return ``[(label, user_agent_seen), ...]`` for each client against the echo server."""
    fixed = {"User-Agent": FIX_UA}
    return [
        ("urllib, default", ua_via_urllib(url)),
        ("requests, default", ua_via_requests(url)),
        ("urllib, with the fix", ua_via_urllib(url, fixed)),
        ("requests, with the fix", ua_via_requests(url, fixed)),
    ]


def verdict(ua: str | None) -> str:
    """Plain-English note for one observed User-Agent. Only claims what staff confirmed."""
    if not ua:
        return "no User-Agent seen"
    if ua.startswith(STAFF_BLOCKED_PREFIX):
        return "staff named this as blocked"
    if ua.startswith("python-requests/"):
        return "unverified (staff: requests works)"
    if ua.startswith("("):
        return "skipped"
    return "descriptive: the fix"


def snippet(name: str) -> str:
    return {"urllib": SNIPPET_URLLIB, "requests": SNIPPET_REQUESTS}[name]


def _width() -> int:
    return min(max(shutil.get_terminal_size((100, 20)).columns - 2, 40), 98)


def _say(text: str, indent: str = "") -> None:
    print(textwrap.fill(text, width=_width(), initial_indent=indent, subsequent_indent=indent))


def _print_observed(rows: list[tuple[str, str | None]]) -> None:
    print(f"  {'client':<24}{'User-Agent the server received':<34}note")
    for label, ua in rows:
        shown = ua if ua is not None else "(none)"
        print(f"  {label:<24}{shown:<34}{verdict(ua)}")


def run(demo: bool = False) -> int:
    print("Upstox Error 1010 (browser_signature_banned): which User-Agent do you send?")
    print("Offline: a local echo server on 127.0.0.1. Upstox is never called.")
    print()
    with echo_server() as url:
        rows = observe(url)
    _print_observed(rows)
    print()
    _say("Upstox staff (Developer @ Upstox) on the community forum: error 1010 is "
         "\"triggered by how the request looks: Python urllib's default User-Agent "
         "(Python-urllib/3.x) gets blocked\". It is not a block on your account, token or app.")
    print()
    print("The fix staff gave: send a descriptive User-Agent header.")
    print()
    for name in ("urllib", "requests"):
        print(f"--- {name} ---")
        print(snippet(name), end="")
        print()
    if not demo:
        print("Not fixed by this (staff say the cause is the request signature, not these):")
        _say("your account, your token, a new app, the cloud server's IP. Staff said Oracle "
             "Cloud IPs are supported. A WebSocket handshake 403 is a separate problem.",
             indent="  ")
        print()
        print("Sources:")
        for s in SOURCES:
            print(f"  {s}")
        print()
        _say("Not verified by this tool: whether Upstox blocks the default requests User-Agent, "
             "or an empty one. No staff post or confirmed result says so.")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="python -m toolkit.upstox_ua_check",
        description="Show the User-Agent each Python client sends (local echo server) "
                    "and the staff-confirmed fix for Upstox Error 1010. Never calls Upstox.",
    )
    p.add_argument("--demo", action="store_true",
                   help="short, clean, screen-recordable run (fits a 100-column terminal)")
    p.add_argument("--snippet", choices=("urllib", "requests"),
                   help="print only the fix for that client and exit")
    args = p.parse_args(argv)
    if args.snippet:
        print(snippet(args.snippet), end="")
        return 0
    return run(demo=args.demo)


if __name__ == "__main__":
    sys.exit(main())
