"""Check a Dhan v2 place-order payload OFFLINE, before you send it.

Self-contained apart from ``toolkit.dhan_security_id`` (the scrip-master lookup, used only for
the optional lot-size and segment checks). Standard library only. It never calls a Dhan
endpoint and never needs, reads or prints an access token.

    python -m toolkit.dhan_order_check order.json
    cat order.json | python -m toolkit.dhan_order_check -
    python -m toolkit.dhan_order_check --field transactionType=BUY --field quantity=1 ...
    python -m toolkit.dhan_order_check --example-bad

Every rule below comes from Dhan's Place Order page (see SOURCES.md). The tool only says
"likely DH-905" or "likely DH-906" where Dhan's own docs or a confirmed forum / GitHub case
supports it. Passing this check does not guarantee Dhan accepts the order: market hours,
margin, the static IP and the access token are checked only by Dhan.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import textwrap
from pathlib import Path
from typing import Any

# Place Order "Request Body Parameters" table (docs.dhanhq.co/api/v2/orders/place-order).
REQUIRED = (
    "transactionType", "exchangeSegment", "productType", "orderType", "validity",
    "securityId", "quantity",
)
ENUMS: dict[str, tuple[str, ...]] = {
    "transactionType": ("BUY", "SELL"),
    "exchangeSegment": ("NSE_EQ", "NSE_FNO", "NSE_COMM", "BSE_EQ", "BSE_FNO", "MCX_COMM"),
    "productType": ("CNC", "INTRADAY", "MARGIN", "MTF"),
    "orderType": ("LIMIT", "MARKET", "STOP_LOSS", "STOP_LOSS_MARKET"),
    "validity": ("DAY", "IOC"),
    "amoTime": ("PRE_OPEN", "OPEN", "OPEN_30", "OPEN_60"),
}
KNOWN_FIELDS = (
    "dhanClientId", "correlationId", "transactionType", "exchangeSegment", "productType",
    "orderType", "validity", "securityId", "quantity", "disclosedQuantity", "price",
    "triggerPrice", "afterMarketOrder", "amoTime", "algoId",
)
CORRELATION_RE = re.compile(r"^[A-Za-z0-9_-]{1,30}$")

# exchangeSegment -> (EXCH_ID, SEGMENT) in the scrip master. Column values are from the
# Instrument List page; NSE_COMM is not mapped there, so it is not checked against the master.
SEGMENT_TO_MASTER = {
    "NSE_EQ": ("NSE", "E"),
    "NSE_FNO": ("NSE", "D"),
    "BSE_EQ": ("BSE", "E"),
    "BSE_FNO": ("BSE", "D"),
    "MCX_COMM": ("MCX", "M"),
}

# Dummy payload for the video: every value is invented, nothing here is a real account.
EXAMPLE_BAD: dict[str, Any] = {
    "dhanClientId": "1000000000",
    "correlationId": "0a12dc8f-1726-45fa-b02c-0e676c667926",
    "transactionType": "BUY",
    "exchangeSegment": "NSE_FNO",
    "productType": "INTRA",
    "orderType": "MARKET",
    "validity": "DAY",
    "securityId": "70001",
    "quantity": 70,
    "price": 156.9,
    "afterMarketOrder": False,
    "amoTime": "OPEN",
}
EXAMPLE_LOT_SIZE = 75

_PREFIX = "  "


def _say(label: str, text: str) -> None:
    """Print ``label + text`` wrapped to the terminal, continuation lines under the text."""
    width = max(shutil.get_terminal_size((100, 20)).columns - 2, 40)
    print(textwrap.fill(label + text, width=width, subsequent_indent=" " * len(label)))


def _article(word: str) -> str:
    return ("an " if word[0] in "aeiou" else "a ") + word


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_payload(
    payload: dict[str, Any],
    rows: list[dict[str, str]] | None = None,
    lot_size: int | None = None,
) -> tuple[list[str], list[str], list[str]]:
    """Return ``(ok, problems, notes)`` as plain-English lines. ``rows`` is the scrip master."""
    ok: list[str] = []
    problems: list[str] = []
    notes: list[str] = []

    # 1. required fields (docs: Required = Yes)
    missing = [f for f in REQUIRED if f not in payload or payload[f] in (None, "")]
    if missing:
        problems.append(
            "required field(s) missing or empty: " + ", ".join(missing)
            + ". Dhan's Place Order page marks them Required. DH-905 is Dhan's code for "
            "'Missing required fields' (likely DH-905)."
        )
    else:
        ok.append("all 7 required fields are present")

    # 2. unknown fields (typos). Not rejected by the docs, so only a note.
    unknown = [k for k in payload if k not in KNOWN_FIELDS]
    if unknown:
        notes.append(
            "field(s) not listed on the Place Order page: " + ", ".join(unknown)
            + ". Check the spelling (names are case sensitive, e.g. securityId, not SecurityID)."
        )

    # 7. price / trigger consistency
    ot = payload.get("orderType")
    price, trig = payload.get("price"), payload.get("triggerPrice")
    side = payload.get("transactionType")
    if ot in ("STOP_LOSS", "STOP_LOSS_MARKET") and (not _is_number(trig) or trig <= 0):
        problems.append(
            f"orderType {ot} needs a triggerPrice above 0 (docs: triggerPrice is the price at "
            "which the order is triggered, for SL-M & SL-L) (likely DH-905)."
        )
    elif ot in ("STOP_LOSS", "STOP_LOSS_MARKET"):
        ok.append("stop-loss order has a triggerPrice")
    if ot == "LIMIT" and (not _is_number(price) or price <= 0):
        problems.append(
            "orderType LIMIT needs a price above 0. A Dhan staff member answered a DH-905 "
            "report with 'the price over here is 0 for a LIMIT order, which is again creating "
            "an error' (MadeForTrade thread 45266) (likely DH-905)."
        )
    if ot == "MARKET" and _is_number(price) and price > 0:
        problems.append(
            f"orderType {ot} with price={price:g}. Dhan staff: 'If you want to place market "
            "order, then keep price as 0' (MadeForTrade thread 38454, a DH-905 report). "
            "Dhan's own sample sends price 0, and Super Orders gave DH-905 'Invalid Price for "
            "orderType' for the same mistake (GitHub dhan-oss/DhanHQ-py #119) "
            "(likely DH-905)."
        )
    if ot == "STOP_LOSS" and _is_number(price) and _is_number(trig) and trig > 0 and price > 0:
        if side == "SELL" and price > trig:
            problems.append(
                f"SELL STOP_LOSS with price {price:g} above triggerPrice {trig:g}. Dhan answered "
                "a SELL stop order like this with DH-906 'Trigger Price should be greater "
                "than Price' (MadeForTrade thread 90739) (likely DH-906)."
            )
        if side == "BUY" and price < trig:
            problems.append(
                f"BUY STOP_LOSS with price {price:g} below triggerPrice {trig:g}. Dhan staff: "
                "for a buy above the market 'the trigger price should be lower than the price' "
                "(MadeForTrade thread 58649, a DH-905 report) (likely DH-905)."
            )

    # 3. enums (docs list the allowed Values exactly, upper case)
    enum_bad = False
    for name, allowed in ENUMS.items():
        if name not in payload or payload[name] in (None, ""):
            continue
        value = payload[name]
        if value not in allowed:
            enum_bad = True
            hint = ""
            if isinstance(value, str) and value.upper() in allowed:
                hint = f" (use upper case: {value.upper()})"
            elif name == "productType" and value == "INTRA":
                hint = (" (Dhan staff: pass INTRADAY; INTRA is only the SDK constant name, "
                        "MadeForTrade thread 39052)")
            elif name == "productType" and value in ("BO", "CO"):
                hint = (" (Dhan staff said bracket orders are being phased out in favour of "
                        "Super Orders, MadeForTrade thread 52615; BO and CO are not on the "
                        "current Place Order page)")
            problems.append(
                f"{name} is {value!r}, but the docs allow only {', '.join(allowed)}{hint}. "
                "A bad parameter value is what DH-905 describes (likely DH-905)."
            )
    if not enum_bad and any(n in payload for n in ENUMS):
        ok.append("enum fields use values the docs list")

    # 9. AMO (docs: afterMarketOrder "Flag for orders placed after market hours")
    amo_flag, amo_time = payload.get("afterMarketOrder"), payload.get("amoTime")
    if amo_time not in (None, "") and amo_flag is not True:
        problems.append(
            "amoTime is set but afterMarketOrder is not true. Dhan staff fixed a DH-905 report "
            "by telling the user to remove amoTime (MadeForTrade thread 44444) and another by "
            "telling them to set afterMarketOrder true for an AMO (thread 45266) "
            "(likely DH-905)."
        )
    if amo_flag is True:
        notes.append(
            "afterMarketOrder is true: Dhan staff said an AMO sent while the market is open "
            "gives DH-905 (thread 44444), and an order sent with the market closed and no AMO "
            "flag gives DH-906 'Market is Closed! Want to place an offline order?' (thread "
            "41327). This tool cannot see the clock on Dhan's side."
        )

    # 5. correlationId constraint (docs: Max 30 chars, Allowed: a-zA-Z0-9-_.)
    cid = payload.get("correlationId")
    if isinstance(cid, str) and not CORRELATION_RE.match(cid):
        problems.append(
            f"correlationId {cid!r} breaks the documented rule: max 30 characters, only "
            "a-z A-Z 0-9 - and _ (no spaces). Dhan staff confirmed the limit after users got "
            "DH-905 on Super Orders (threads 56911, 56977); not shown for plain orders "
            "(possibly DH-905)."
        )
    elif isinstance(cid, str):
        ok.append("correlationId follows the documented format")

    # 4. types (docs: securityId string, quantity int, price float, ...)
    type_bad = False

    def bad_type(name: str, expected: str, v: Any) -> None:
        nonlocal type_bad
        type_bad = True
        problems.append(
            f"{name} is {_article(type(v).__name__)} ({v!r}); the docs say {expected}. "
            "Wrong types fall under DH-905 'bad values for parameters' (likely DH-905)."
        )

    sid = payload.get("securityId")
    if sid not in (None, "") and not isinstance(sid, str):
        bad_type("securityId", "string, e.g. \"14366\"", sid)
    for name in ("quantity", "disclosedQuantity"):
        v = payload.get(name)
        if v is not None and not _is_int(v):
            bad_type(name, "int", v)
    for name in ("price", "triggerPrice"):
        v = payload.get(name)
        if v is not None and not _is_number(v):
            bad_type(name, "float (a JSON number)", v)
    v = payload.get("afterMarketOrder")
    if v is not None and not isinstance(v, bool):
        bad_type("afterMarketOrder", "boolean (true/false, not text)", v)
    for name in ("dhanClientId", "correlationId", "algoId"):
        v = payload.get(name)
        if v is not None and not isinstance(v, str):
            bad_type(name, "string", v)
    if not type_bad and payload:
        ok.append("field types match the docs (securityId string, quantity int, ...)")

    # 6. quantity positive
    q = payload.get("quantity")
    if _is_int(q) and q <= 0:
        problems.append(f"quantity is {q}; it must be a positive number of units "
                        "(possibly DH-905).")

    # 8. disclosedQuantity (docs: "keep >30% of quantity")
    dq = payload.get("disclosedQuantity")
    if _is_int(q) and q > 0 and _is_int(dq) and dq > 0:
        if dq > q:
            problems.append(f"disclosedQuantity {dq} is more than quantity {q} "
                            "(possibly DH-905).")
        elif dq * 100 <= q * 30:
            problems.append(
                f"disclosedQuantity {dq} is not more than 30% of quantity {q}. The docs say "
                "'keep >30% of quantity'; code not named in the docs."
            )

    # 10. scrip master: securityId belongs to the segment, quantity is a lot multiple
    seg = payload.get("exchangeSegment")
    if rows is not None and isinstance(sid, str) and sid and seg in SEGMENT_TO_MASTER:
        exch, segment = SEGMENT_TO_MASTER[seg]
        found = [r for r in rows if r.get("SECURITY_ID", "").strip() == sid]
        match = [r for r in found
                 if r.get("EXCH_ID", "").strip() == exch
                 and r.get("SEGMENT", "").strip() == segment]
        if not found:
            problems.append(
                f"securityId {sid} is not in today's Dhan scrip master. Expired contracts and "
                "IDs from another day or another broker are common causes. Dhan's data API "
                "has a dedicated 'Invalid SecurityId' code (813); for orders the docs do not "
                "say which code you get, so this tool does not guess (DH-905 or DH-906)."
            )
        elif not match:
            where = ", ".join(sorted({f"{r.get('EXCH_ID', '').strip()}/"
                                      f"{r.get('SEGMENT', '').strip()}" for r in found}))
            problems.append(
                f"securityId {sid} exists, but under {where}, not {exch}/{segment} "
                f"({seg}). The Place Order page tells you to take securityId and "
                "exchangeSegment together from the instrument list; the docs do not name "
                "the code (possibly DH-905)."
            )
        else:
            ok.append(f"securityId {sid} belongs to {seg} in the scrip master")
            is_option = match[0].get("INSTRUMENT", "").strip().startswith("OPT")
            if ot == "STOP_LOSS_MARKET" and is_option:
                problems.append(
                    "STOP_LOSS_MARKET on an option contract. Dhan staff: 'SLM (Stop Loss Market) "
                    "orders are only allowed for Futures and Equity segments. SLM orders are not "
                    "allowed for the Options segment', use STOP_LOSS (MadeForTrade thread 63567, "
                    "a DH-906 'Basic Validation Failed' report) (likely DH-906)."
                )
            lot = _lot_size(match[0])
            if lot and _is_int(q) and q > 0:
                if q % lot:
                    problems.append(_lot_problem(
                        q, lot, match[0].get("DISPLAY_NAME", "").strip()))
                else:
                    ok.append(f"quantity {q} is a multiple of the lot size {lot:g}")
    elif rows is None and lot_size and _is_int(q) and q > 0:
        if q % lot_size:
            problems.append(_lot_problem(q, lot_size, "lot size given with --lot-size"))
        else:
            ok.append(f"quantity {q} is a multiple of the lot size {lot_size}")
    elif rows is None and sid:
        if ot == "STOP_LOSS_MARKET" and seg in ("NSE_FNO", "BSE_FNO"):
            notes.append("STOP_LOSS_MARKET in F&O: Dhan staff say it is allowed for futures "
                         "but not for options (MadeForTrade thread 63567, DH-906); check "
                         "the contract.")
        notes.append("scrip-master checks (securityId vs segment, lot size) were skipped.")

    # 11. things only Dhan can check
    notes.append(
        "not checkable offline: static IP whitelist (docs: required for order placement, "
        "orders only go through from it; since Apr 2026 users report a wrong IP comes back as "
        "DH-905 with the message 'Invalid IP', threads 63464 and 63927), access token (valid "
        "24 hours), market hours, margin, account permissions."
    )
    return ok, problems, notes


def _lot_problem(q: int, lot: float, source: str) -> str:
    return (
        f"quantity {q} is not a multiple of the lot size {lot:g} ({source}). Derivatives "
        "trade in whole lots. Dhan staff: 'for F&O, quantity needs to be a multiple of lot "
        "size' after a DH-905 report (MadeForTrade thread 45959) (likely DH-905)."
    )


def _lot_size(row: dict[str, str]) -> float:
    try:
        lot = float(row.get("LOT_SIZE", "").strip())
    except ValueError:
        return 0.0
    return lot if lot > 1 else 0.0


def parse_fields(pairs: list[str]) -> dict[str, Any]:
    """``--field name=value`` -> payload. Values are read as JSON when they parse, else text."""
    out: dict[str, Any] = {}
    for pair in pairs:
        if "=" not in pair:
            raise ValueError(f"--field needs name=value, got {pair!r}")
        name, _, raw = pair.partition("=")
        try:
            out[name.strip()] = json.loads(raw)
        except json.JSONDecodeError:
            out[name.strip()] = raw
    return out


def load_payload(source: str) -> dict[str, Any]:
    text = sys.stdin.read() if source == "-" else Path(source).read_text(encoding="utf-8")
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("the payload must be a JSON object { ... }")
    return data


def run(payload: dict[str, Any], rows: list[dict[str, str]] | None,
        lot_size: int | None = None) -> int:
    # Never echo secrets: the token is a header, not a body field, but drop it if pasted.
    shown = {k: v for k, v in payload.items() if k.lower() not in ("access-token", "accesstoken")}
    ok, problems, notes = check_payload(shown, rows, lot_size)
    print("Dhan place-order check (offline, no request is sent)")
    for line in ok:
        _say("  OK: ", line)
    for line in problems:
        _say("  PROBLEM: ", line)
    for line in notes:
        _say("  NOTE: ", line)
    if problems:
        print(f"{len(problems)} problem(s) found. Fix these before sending.")
        return 1
    print("No problems found against the documented rules.")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="python -m toolkit.dhan_order_check",
        description="Check a Dhan v2 place-order payload offline. Never needs an access token.",
    )
    p.add_argument("file", nargs="?", help="JSON file with the order body, or - for stdin")
    p.add_argument("--field", action="append", default=[], metavar="NAME=VALUE",
                   help="set one payload field (repeatable); numbers, true/false read as JSON")
    p.add_argument("--example-bad", action="store_true",
                   help="check a built-in broken payload (dummy values) and exit")
    p.add_argument("--offline-skip-master", action="store_true",
                   help="do not read the scrip master (skips lot size / segment checks)")
    p.add_argument("--lot-size", type=int, metavar="N",
                   help="lot size to check quantity against when the scrip master is skipped")
    p.add_argument("--csv", type=Path, help="use this local scrip master instead of downloading")
    args = p.parse_args(argv)

    try:
        if args.example_bad:
            payload = dict(EXAMPLE_BAD)
            args.offline_skip_master = True
            args.lot_size = args.lot_size or EXAMPLE_LOT_SIZE
        elif args.file:
            payload = load_payload(args.file)
        elif args.field:
            payload = {}
        else:
            p.error("give a JSON file, '-' for stdin, --field flags, or --example-bad")
        payload.update(parse_fields(args.field))
    except (OSError, ValueError) as exc:  # JSONDecodeError is a ValueError
        print(f"error: {exc}", file=sys.stderr)
        return 2

    rows = None
    if not args.offline_skip_master:
        from toolkit.dhan_security_id import get_scrip_master, read_rows  # lazy

        try:
            rows = read_rows(args.csv or get_scrip_master())
        except (OSError, RuntimeError) as exc:
            print(f"note: scrip master not available ({exc}); skipping those checks",
                  file=sys.stderr)
    return run(payload, rows, args.lot_size)


if __name__ == "__main__":
    sys.exit(main())
