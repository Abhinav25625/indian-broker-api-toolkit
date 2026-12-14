# Sources

Every broker fact encoded in this repo, with the official page it came from and the exact line.
Checked 14 Dec 2026. Anything that could not be verified was left out.

## Zerodha Kite Connect

| Fact | URL | Exact quoted line |
|---|---|---|
| Login URL | https://kite.trade/docs/connect/v3/user/ | `https://kite.zerodha.com/connect/login?v=3&api_key=xxx` |
| request_token comes back as a query parameter | https://kite.trade/docs/connect/v3/user/ | "A successful login comes back with a request_token as a URL query parameter to the redirect URL registered on the developer console for that api_key." |
| Checksum formula (plain SHA-256, not HMAC) | https://kite.trade/docs/connect/v3/user/ | "checksum SHA-256 hash of (api_key + request_token + api_secret)" |
| Same formula in the official SDK | https://github.com/zerodha/pykiteconnect/blob/master/kiteconnect/connect.py | `h = hashlib.sha256(self.api_key.encode("utf-8") + request_token.encode("utf-8") + api_secret.encode("utf-8"))` |
| request_token is one-time, lives minutes | https://kite.trade/docs/connect/v3/user/ | "The one-time token obtained after the login flow. This token's lifetime is only a few minutes and it is meant to be exchanged for an access_token immediately after being obtained" |
| TokenException meaning | https://kite.trade/docs/connect/v3/exceptions/ | "Preceded by a 403 header, this indicates the expiry or invalidation of an authenticated session. This can be caused by the user logging out, a natural expiry, or the user logging into another Kite instance. When you encounter this error, you should clear the user's session and re-initiate a login." |
| Error message "Invalid checksum" (TokenException, HTTP 403) | https://kite.trade/forum/discussion/16188/invalid-checksum-while-generating-access-token-using-python-kite-connect-5-2-1 | `{"status":"error","error_type":"TokenException","message":"Invalid checksum."}` (older posts show the backticked form: https://kite.trade/forum/discussion/10076/invalid-checksum-issue, "Invalid `checksum`.") |
| Message "Token is invalid or has expired" | https://kite.trade/forum/discussion/16206/fresh-request-token-rejected-by-session-token-with-http-403-token-is-invalid-or-has-expired | thread title: "Fresh request_token rejected by /session/token with HTTP 403 - Token is invalid or has expired" |
| Rate limits: Quote | https://kite.trade/docs/connect/v3/exceptions/ | "Quote 1req/second" |
| Historical candle | same | "Historical candle 3req/second" |
| Order placement | same | "Order placement 10req/second" |
| All other endpoints | same | "All other endpoints 10req/second" |
| Order caps | same | "There are limitations at 400 orders per minute and 10 orders per second." / "a single user/API key will not be able to place more than 5000 orders per day." |
| Modification cap | same | "a maximum of 25 modifications are allowed per order. Post that user has to cancel the order and place it again." |

Note on the two messages: the Kite docs do not list message strings. They are quoted from
responses shown in threads on the official forum, and only used to pick which explanation to
print. The explanations themselves come from the documentation lines above. The forum is
community-run, so those two strings are the least formal facts in this repo.

## Dhan

| Fact | URL | Exact quoted line |
|---|---|---|
| Trading error codes DH-901 to DH-910 | https://docs.dhanhq.co/api/v2/annexure (Markdown: https://docs.dhanhq.co/markdown/api/v2/annexure.md) | Table "Trading API Error", e.g. "`DH-905` \| Missing required fields, bad values for parameters etc." (all ten rows are in `toolkit/dhan_errors.py`, wording copied from the table) |
| Data API error codes 800, 804-814 | same | Table "Data API Error", e.g. "`805` \| Too many requests or connections — further requests may result in blocking" |
| Error body shape | https://docs.dhanhq.co/llms-full.txt (Errors section) | `{"errorType": "", "errorCode": "", "errorMessage": ""}` |
| Rate-limit response example (RL001) | https://docs.dhanhq.co/api/v2/rate-limits | `"errorCode": "RL001", "errorMessage": "Too many requests. Please retry after 1 second."` |
| Order APIs | https://docs.dhanhq.co/api/v2/rate-limits | "Order APIs \| 10 req/sec \| — \| 7,000" (daily limit) |
| Data APIs | same | "Data APIs \| 5 req/sec \| — \| 100,000" |
| Market Quote | same | "Market Quote \| 1 req/sec \| 1,000 instruments" |
| Option Chain | same | "1 request per 3 seconds per underlying/expiry combination"; "10 unique scrips per 8 seconds" |
| Non Trading APIs | same | "20 req/sec Unlimited per minute and per hour" |
| Scrip master URL (detailed) | https://docs.dhanhq.co/api/v2/instruments | `https://images.dhan.co/api-data/api-scrip-master-detailed.csv` |
| Column meanings (EXCH_ID, SEGMENT, INSTRUMENT, UNDERLYING_SYMBOL, SYMBOL_NAME, DISPLAY_NAME, SERIES, LOT_SIZE, SM_EXPIRY_DATE, STRIKE_PRICE, OPTION_TYPE) | same | Column Description table, e.g. "`OPTION_TYPE` \| `CE` (Call) or `PE` (Put)" |
| Instrument values OPTIDX / OPTSTK / FUTIDX / FUTSTK / EQUITY | https://docs.dhanhq.co/api/v2/annexure | Table "Instrument": "`OPTIDX` Options of Index", "`FUTSTK` Futures of Stock", "`EQUITY` Equity" |
| Real CSV header (test fixture) | https://images.dhan.co/api-data/api-scrip-master-detailed.csv (first 4 KB only) | `EXCH_ID,SEGMENT,SECURITY_ID,ISIN,INSTRUMENT,UNDERLYING_SECURITY_ID,UNDERLYING_SYMBOL,SYMBOL_NAME,DISPLAY_NAME,INSTRUMENT_TYPE,SERIES,LOT_SIZE,SM_EXPIRY_DATE,STRIKE_PRICE,OPTION_TYPE,...` (header only; every fixture row is invented) |

Not verified, therefore not in the code: any Kite message for a wrong api_key, the exact query
parameters Kite appends besides request_token (the tool parses `status` and `action` if present
but does not rely on them), and a Kite per-minute limit for non-order endpoints.
