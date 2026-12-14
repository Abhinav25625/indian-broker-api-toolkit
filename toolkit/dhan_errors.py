"""Explain Dhan API error codes.

Self-contained, standard library only.

    python -m toolkit.dhan_errors DH-905
    python -m toolkit.dhan_errors 805
    python -m toolkit.dhan_errors --list

``official`` is the wording from Dhan's annexure (see SOURCES.md). ``checks`` are conservative
things to look at first; they are suggestions, not diagnoses.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class ErrorInfo:
    code: str
    kind: str
    official: str
    checks: tuple[str, ...]


def _e(code: str, kind: str, official: str, *checks: str) -> ErrorInfo:
    return ErrorInfo(code, kind, official, checks)


_TOKEN_CHECKS = (
    "client id and access token are the pair generated for the same Dhan account",
    "the access token has not expired (renew or regenerate it)",
    "no stray spaces or newlines were copied with the token",
)

ERRORS: dict[str, ErrorInfo] = {
    e.code: e
    for e in (
        # Trading API errors
        _e("DH-901", "Invalid Authentication",
           "Client ID or user generated access token is invalid or expired", *_TOKEN_CHECKS),
        _e("DH-902", "Invalid Access",
           "User has not subscribed to Data APIs or does not have access to Trading APIs",
           "Data APIs are subscribed on the account if you call a data endpoint",
           "Trading API access is enabled on the account"),
        _e("DH-903", "User Account",
           "Errors related to User's Account — check if required segments are activated",
           "the segment you trade (equity, F&O, commodity) is activated on the account"),
        _e("DH-904", "Rate Limit", "Too many requests — try throttling API calls",
           "request rate against Dhan's documented limits (see README)",
           "retries are spaced out (backoff) instead of fired in a tight loop",
           "a shared rate limiter in front of all calls (see toolkit.rate_limiter)"),
        _e("DH-905", "Input Exception", "Missing required fields, bad values for parameters etc.",
           "every required field of the endpoint is present",
           "field types (numbers vs strings) and enum values match the API reference",
           "security id and exchange segment belong together (see toolkit.dhan_security_id)"),
        _e("DH-906", "Order Error", "Incorrect request for order - cannot be processed",
           "the order fields are valid for the product and order type chosen",
           "the market is open for the segment (the API may reject offline orders)",
           "the instrument is tradable and the quantity is a valid multiple of the lot size"),
        _e("DH-907", "Data Error",
           "Unable to fetch data due to incorrect parameters or no data present",
           "security id, segment, instrument type and date range",
           "that data actually exists for that instrument and period"),
        _e("DH-908", "Internal Server Error",
           "Server was not able to process request - occurs rarely",
           "retry once after a short wait; if it persists, contact Dhan support"),
        _e("DH-909", "Network Error", "API was unable to communicate with backend system",
           "retry after a short wait; if it persists, contact Dhan support",
           "for orders, look up the order book before re-sending so you do not double-place"),
        _e("DH-910", "Others", "Error originating from other reasons",
           "the full error message in the response body",
           "contact Dhan support if the message is not self-explanatory"),
        # Data API errors
        _e("800", "Data API", "Internal Server Error",
           "retry after a short wait; if it persists, contact Dhan support"),
        _e("804", "Data API", "Requested number of instruments exceeds limit",
           "the number of instruments per request against the documented per-request cap"),
        _e("805", "Data API",
           "Too many requests or connections — further requests may result in blocking",
           "request rate and number of open connections",
           "stop and back off rather than retrying immediately"),
        _e("806", "Data API", "Data APIs not subscribed",
           "Data APIs are subscribed on the account"),
        _e("807", "Data API", "Access token is expired", "regenerate or renew the access token"),
        _e("808", "Data API", "Authentication Failed — Client ID or Access Token invalid",
           *_TOKEN_CHECKS),
        _e("809", "Data API", "Access token is invalid", *_TOKEN_CHECKS),
        _e("810", "Data API", "Client ID is invalid",
           "the client id matches the account the token was generated for"),
        _e("811", "Data API", "Invalid Expiry Date", "expiry value and its format"),
        _e("812", "Data API", "Invalid Date Format",
           "date strings match the format in the API reference"),
        _e("813", "Data API", "Invalid SecurityId",
           "the security id exists in the current scrip master (see toolkit.dhan_security_id)"),
        _e("814", "Data API", "Invalid Request", "the request body against the API reference"),
        # Rate-limit response shown on Dhan's rate limits page
        _e("RL001", "Rate limit response",
           "Too many requests. Please retry after 1 second.",
           "request rate against Dhan's documented limits (see README)"),
    )
}


def normalise(code: str | int) -> str:
    """'905', 905, 'dh905', 'DH-905' -> 'DH-905'; '805' stays '805'."""
    text = str(code).strip().upper().replace("_", "-")
    if text.startswith("DH") and not text.startswith("DH-"):
        text = "DH-" + text[2:].lstrip("-")
    if text.isdigit() and 900 <= int(text) <= 910:
        text = f"DH-{text}"
    return text


def explain(code: str | int) -> ErrorInfo:
    """Return the ErrorInfo for a code. Raises KeyError for codes not in the official docs."""
    key = normalise(code)
    try:
        return ERRORS[key]
    except KeyError:
        raise KeyError(f"{code!r} is not a code listed in Dhan's official docs") from None


def explain_response(body: dict) -> ErrorInfo:
    """Explain a Dhan error body ``{"errorType":..., "errorCode":..., "errorMessage":...}``."""
    return explain(body.get("errorCode", ""))


def format_info(info: ErrorInfo) -> str:
    lines = [f"{info.code}  [{info.kind}]", f"  Official: {info.official}", "  Check:"]
    lines += [f"   - {c}" for c in info.checks]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="python -m toolkit.dhan_errors",
        description="Explain a Dhan API error code (DH-901..DH-910, data API 800..814).",
    )
    p.add_argument("code", nargs="?", help="e.g. DH-905 or 805")
    p.add_argument("--list", action="store_true", help="list all known codes")
    args = p.parse_args(argv)
    if args.list:
        for info in ERRORS.values():
            print(f"{info.code:7} {info.kind:22} {info.official}")
        return 0
    if not args.code:
        p.error("give an error code or --list")
    try:
        print(format_info(explain(args.code)))
    except KeyError as exc:
        print(f"error: {exc.args[0]}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
