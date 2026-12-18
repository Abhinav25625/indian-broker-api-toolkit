# Indian Broker API Toolkit

[![ci](https://github.com/Abhinav25625/indian-broker-api-toolkit/actions/workflows/ci.yml/badge.svg)](https://github.com/Abhinav25625/indian-broker-api-toolkit/actions/workflows/ci.yml)

A small set of tested helpers for common Zerodha Kite Connect and Dhan API problems. Each tool is one self-contained file you can copy on its own, runs with `python -m toolkit.<name> --help`, and uses only the standard library. The official SDKs (`kiteconnect`, `dhanhq`) are imported lazily and only where a live call needs them.

| Tool | Purpose |
|---|---|
| `toolkit/kite_login_check.py` | Diagnose Kite "Invalid checksum" / "Token is invalid or has expired" login errors |
| `toolkit/dhan_security_id.py` | Find Dhan security IDs (equity, options, futures) from the official scrip master |
| `toolkit/dhan_errors.py` | Explain Dhan error codes (DH-901 to DH-910, data API 800 to 814) |
| `toolkit/dhan_order_check.py` | Check a Dhan place-order payload offline for the usual DH-905 / DH-906 causes |
| `toolkit/upstox_ua_check.py` | Show the User-Agent your Python client sends and the staff-confirmed fix for Upstox Error 1010 |
| `toolkit/rate_limiter.py` | Thread-safe token-bucket limiter for any broker SDK |

## Install

```bash
git clone https://github.com/Abhinav25625/indian-broker-api-toolkit
cd indian-broker-api-toolkit
pip install -e ".[dev]"      # add ".[kite]" or ".[dhan]" only for live SDK calls
```

Python 3.11+ (CI runs 3.11 to 3.14).

## Quick start

### Kite login check

```bash
export KITE_API_KEY=... KITE_API_SECRET=...
python -m toolkit.kite_login_check --offline        # no network call
```

It masks the key, never prints the secret, flags stray spaces, newlines and quotes, prints the official login URL, parses the redirect URL you paste back, and shows the first 8 characters of the checksum (SHA-256 of `api_key + request_token + api_secret`). Without `--offline` it exchanges the token through the official SDK and explains known errors; unknown errors print the raw message plus a checklist. It does not log in for you and never touches passwords or TOTP.

### Dhan security IDs

```bash
python -m toolkit.dhan_security_id equity RELIANCE
python -m toolkit.dhan_security_id option NIFTY 2026-12-29 24000 CE
python -m toolkit.dhan_security_id future NIFTY 2026-12-29
```

```python
from toolkit.dhan_security_id import get_scrip_master, read_rows, find_option
rows = read_rows(get_scrip_master())          # downloaded once per day, date in the file name
print(find_option(rows, "NIFTY", "2026-12-29", 24000, "CE").security_id)
```

No match or several matches raise `NoMatch` / `AmbiguousMatch` with the candidates listed.

### Dhan error codes

```bash
python -m toolkit.dhan_errors DH-905
python -m toolkit.dhan_errors --list
```

```python
from toolkit.dhan_errors import explain
info = explain("DH-904")   # official wording + things to check
```

### Dhan order check (DH-905 / DH-906)

```bash
python -m toolkit.dhan_order_check order.json              # or "-" to read stdin
python -m toolkit.dhan_order_check --field transactionType=BUY --field quantity=75 ...
python -m toolkit.dhan_order_check --offline-skip-master order.json   # no scrip-master download
python -m toolkit.dhan_order_check --example-bad            # built-in broken payload, dummy values
python -m toolkit.dhan_order_check --offline-skip-master --lot-size 75 order.json   # lot check without the master
```

It checks the body you are about to POST to `/v2/orders` against Dhan's Place Order page: the seven required fields, the exact upper-case enum values, the field types (`securityId` is a string, `quantity` an int, `afterMarketOrder` a real boolean), the `correlationId` format, `triggerPrice` for stop-loss orders, `price` for LIMIT, and `disclosedQuantity`. With the scrip master (same cache as `dhan_security_id`) it also checks that the `securityId` belongs to the `exchangeSegment` and that `quantity` is a multiple of the lot size. Output is `OK:` / `PROBLEM:` / `NOTE:` lines; a PROBLEM names DH-905 or DH-906 only where the docs or a confirmed case support it. Exit code 1 means problems were found.

It never sends a request and never needs an access token. It cannot see the static IP whitelist, token expiry, market hours or margin: only Dhan checks those. Passing is not a guarantee that Dhan accepts the order.

### Upstox Error 1010 (browser_signature_banned)

```bash
python -m toolkit.upstox_ua_check --demo          # short run, fits a 100-column terminal
python -m toolkit.upstox_ua_check                 # same plus what does not fix it and the sources
python -m toolkit.upstox_ua_check --snippet urllib      # or: requests
```

Upstox's API sits behind Cloudflare. A request that comes back `HTTP 403` with `Error 1010` / `browser_signature_banned` is, per an Upstox developer on the community forum, "triggered by how the request looks: Python urllib's default User-Agent (Python-urllib/3.x) gets blocked", not a block on your account, token or app. The fix they give is to send a descriptive `User-Agent` header (for example `MyApp/1.0`).

The tool starts a tiny echo server on `127.0.0.1`, calls it with urllib, with `requests` (if installed) and with the fix, and prints the User-Agent each one really sent. It then prints the fix as a short snippet for both clients. It never calls Upstox and never needs a token (the snippets use the dummy `YOUR_ACCESS_TOKEN`). It does not claim anything about whether the default `requests` header is blocked, because no staff post or confirmed result says so; see [SOURCES.md](SOURCES.md).

### Rate limiter

```python
from toolkit.rate_limiter import RateLimiter

limiter = RateLimiter(10, per=1, also=[(400, 60)])   # 10 per second and 400 per minute

with limiter:
    kite.place_order(...)

@limiter
def send(order): ...
```

A full bucket allows a burst of `rate` calls, then refills continuously. This limits your side only, so keep some headroom.

## Documented limits

Numbers below are copied from the official docs; sources and exact lines are in [SOURCES.md](SOURCES.md).

| Broker | Scope | Limit | Docs |
|---|---|---|---|
| Kite | Quote | 1 request/second | [link](https://kite.trade/docs/connect/v3/exceptions/) |
| Kite | Historical candle | 3 requests/second | same |
| Kite | Order placement | 10 requests/second | same |
| Kite | All other endpoints | 10 requests/second | same |
| Kite | Orders | 400 per minute, 5000 per day per user/API key | same |
| Kite | Order modifications | 25 per order | same |
| Dhan | Order APIs | 10 requests/second, 7,000/day | [link](https://docs.dhanhq.co/api/v2/rate-limits) |
| Dhan | Data APIs | 5 requests/second, 100,000/day | same |
| Dhan | Market quote | 1 request/second, 1,000 instruments per request | same |
| Dhan | Option chain | 1 request per 3 seconds; 10 unique scrips per 8 seconds | same |
| Dhan | Non-trading APIs | 20 requests/second | same |

## Tests

```bash
pytest -q
ruff check .
```

Unit-tested offline; live calls use the official SDKs. The tests use a fake clock and a fixture CSV (real Dhan header, invented rows), so nothing touches the network.

Not affiliated with Zerodha, Dhan or Upstox. Not investment advice.

Questions or need help adapting this to your setup? Open an issue.

## License

MIT
