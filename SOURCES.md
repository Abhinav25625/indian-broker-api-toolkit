# Sources

Every broker fact encoded in this repo, with the official page it came from and the exact line.
Checked 14 Dec 2026 (Upstox section: 18 Dec 2026). Anything that could not be verified was left out.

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
| Place Order: required fields | https://docs.dhanhq.co/api/v2/orders/place-order (Markdown: https://docs.dhanhq.co/markdown/api/v2/orders/place-order.md) | Request Body Parameters table, "Required = Yes" for transactionType, exchangeSegment, productType, orderType, validity, securityId, quantity; "No" for dhanClientId, correlationId, disclosedQuantity, price, triggerPrice, afterMarketOrder, amoTime, algoId |
| Place Order: types | same | "\| securityId \| string \| Yes \| Exchange standard ID for each scrip." / "\| quantity \| int \| Yes \| Number of shares for the order" / "\| price \| float \| No \|" / "\| afterMarketOrder \| boolean \| No \|" |
| Place Order: enum values | same | "Values: `BUY`, `SELL`." / "`NSE_EQ`, `NSE_FNO`, `NSE_COMM`, `BSE_EQ`, `BSE_FNO`, `MCX_COMM`." / "`CNC`, `INTRADAY`, `MARGIN`, `MTF`." / "`LIMIT`, `MARKET`, `STOP_LOSS`, `STOP_LOSS_MARKET`." / "`DAY`, `IOC`." / "`PRE_OPEN`, `OPEN`, `OPEN_30`, `OPEN_60`." |
| Place Order: correlationId format | same | "Max 30 chars, Allowed: a-zA-Z0-9-_." |
| Place Order: triggerPrice | same | "Price at which order is triggered (for SL-M & SL-L)" |
| Place Order: disclosedQuantity | same | "Number of shares visible (keep >30% of quantity)" |
| Place Order: sample sends price 0 for a MARKET order | same | `"orderType": "MARKET", ... "price": 0, "triggerPrice": 0, "afterMarketOrder": false` |
| Place Order: static IP | same + https://docs.dhanhq.co/markdown/api/v2/authentication.md | "Whitelist your static IP. Orders only go through from it." / "Static IP is only required while using Order Placement APIs including Orders and Super Order." |
| Access token life | https://docs.dhanhq.co/markdown/api/v2/authentication.md | "Generate Access Token / API Key to generate an Access Token valid for 24 hours" |
| Place Order status codes | place-order page | "\| 400 \| Bad Request \|" (the DH code is in the response body, see the error body shape above) |
| Exchange segment names | https://docs.dhanhq.co/markdown/api/v2/annexure.md | Table "Exchange Segment": `NSE_EQ`, `NSE_FNO`, `BSE_EQ`, `MCX_COMM`, `BSE_FNO` (annexure has no NSE_COMM row, the Place Order page does) |
| EXCH_ID / SEGMENT values in the scrip master | https://docs.dhanhq.co/markdown/api/v2/instruments.md | "`EXCH_ID` \| Exchange - `NSE` `BSE` `MCX`" / "`SEGMENT` \| `C` (Currency), `D` (Derivatives), `E` (Equity), `M` (Commodity)" (mapping NSE_FNO to NSE/D etc. is the tool's reading of these two tables) |
| Lot size column | same | "`LOT_SIZE` \| Lot Size" |
| DH-905 case: wrong price for the order type (Super Order) | https://github.com/dhan-oss/DhanHQ-py/issues/119 | `'error_code': 'DH-905', ... 'error_message': 'Invalid Price for orderType'`; Dhan maintainer: "this looks like a miss on the library" (the SDK required price > 0 for a MARKET leg) |
| DH-905 case: wrong HTTP method/headers (not an order) | https://github.com/dhan-oss/DhanHQ-py/issues/108 | Dhan: "The error you were seeing (`DH-905 Missing required fields`) was because the endpoint expects a `GET` request with only the `access-token` header" |
| DH-905 case: lot size (forum) | https://madefortrade.in/t/45959 | Dhan staff: "for F&O, quantity needs to be a multiple of lot size to place the order" (asker then: "now I can place order") |
| DH-905 case: MARKET with a price (forum) | https://madefortrade.in/t/38454 | Dhan staff: "If you want to place market order, then keep price as 0" |
| DH-905 case: LIMIT with price 0, AMO flag (forum) | https://madefortrade.in/t/45266 | Dhan staff: "You need to add after_market_order as true in case you are trying to place AMO order." |
| DH-905 case: AMO flag / amoTime (forum) | https://madefortrade.in/t/44444 | Dhan staff: "Looks like you are trying to place afterMarketOrder when markets are on." |
| DH-905 case: invalid orderType "SL" (forum) | https://madefortrade.in/t/58649 | Dhan staff: "please ensure that the orderType in the payload is set to STOP_LOSS instead of SL" |
| DH-905 case: BUY stop-loss price vs trigger (forum) | https://madefortrade.in/t/58649 | Dhan staff: "the trigger price should be lower than the price you specify" (BUY above market) |
| DH-906 case: SELL stop price vs trigger (forum) | https://madefortrade.in/t/90739 | Dhan error message: "Trigger Price should be greater than Price" (third-party library user; SELL, price above trigger) |
| DH-906 case: SLM on options (forum) | https://madefortrade.in/t/63567 | Dhan staff: "SLM orders are not allowed for the Options segment" (message "Basic Validation Failed") |
| DH-905 case: correlationId over 30 chars (forum, Super Order) | https://madefortrade.in/t/56911 and https://madefortrade.in/t/56977 | Dhan staff: "The correlation ID for super order should be <= 30 characters" |
| BO / CO product types phased out (forum) | https://madefortrade.in/t/52615 | Dhan staff: "We are phasing our bracket orders due to its limitations" |
| DH-905 "Invalid IP" (forum, 2026) | https://madefortrade.in/t/63927 and https://madefortrade.in/t/63464 | `"errorCode":"DH-905","errorMessage":"Invalid IP"`; the docs do not name this code |

Forum rows above (madefortrade.in) are Dhan staff replies in a community forum, not documentation; they were read on 14 Dec 2026 and can go out of date.

## Upstox (Error 1010 / browser_signature_banned)

Read 18 Dec 2026, read-only (public community JSON, public GitHub). The community is run by Upstox and the quoted replies are by staff accounts (`Ketan`, forum title "Developer @ Upstox", and `Anand_Sajankar`), not documentation, so they can go out of date. `toolkit/upstox_ua_check.py` only uses the rows marked CONFIRMED.

| Fact | URL | Exact quoted line |
|---|---|---|
| Cause: urllib's default User-Agent (CONFIRMED, staff) | https://community.upstox.com/t/18023 | "Cloudflare error 1010 (browser_signature_banned) isn't a block on your account or token. It's triggered by how the request looks: Python urllib's default User-Agent (Python-urllib/3.x) gets blocked." |
| Fix: descriptive User-Agent, non-SDK clients allowed (CONFIRMED, staff) | https://community.upstox.com/t/18023 | "Non-SDK clients: These are allowed. Send a descriptive User-Agent (for example MyApp/1.0) along with Accept: application/json and Authorization: Bearer <token>. The requests library, as used in the documented sample code, works too." |
| Same fix with code (CONFIRMED, staff) | https://community.upstox.com/t/18287 | "It's triggered by how the request looks, most commonly Python urllib's default User-Agent (Python-urllib/3.x). To fix it, send a descriptive User-Agent header:" followed by `"User-Agent": "MyApp/1.0",` in a urllib `Request(url, headers={...})` |
| Not account, token, entitlement (CONFIRMED, staff) | https://community.upstox.com/t/18287 | "It isn't a block on your account, token or app, and no extra activation or entitlement is needed." |
| Not the cloud server's IP (CONFIRMED, staff) | https://community.upstox.com/t/18464 | "This isn't related to your account or your Oracle Cloud IP." |
| WebSocket 403 is a separate problem (CONFIRMED, staff) | https://community.upstox.com/t/18464 | "The handshake 403 is separate from Cloudflare." |
| Works on other endpoints (CONFIRMED, staff) | https://community.upstox.com/t/18999 | "Yes, the same fix applies to the Market Status endpoint, and the Analytics Token supports it." |
| User result: urllib blocked, own UA works (user-reported) | https://community.upstox.com/t/16758 | "Python diagnostic request \| Python-urllib/3.12 \| HTTP 403, Cloudflare Error 1010, browser_signature_banned" / "Production application request \| CapitalMarketScanner/0.2 (+local research dashboard) \| HTTP 200, one candle returned" |
| Staff confirm the fix worked | https://community.upstox.com/t/17890 | "Yes. Cloudflare blocked the request because of urllib's default User-Agent. A descriptive application User-Agent like yours is the right setup." |
| Error body | https://community.upstox.com/t/16038 | `"error_code":1010,"error_name":"browser_signature_banned"` ... `"retryable":false` ... `"what_you_should_do":"Do not retry. Your user-agent has been banned by the site owner."` |
| Official SDK's User-Agent | https://github.com/upstox/upstox-python/blob/0516eb00c5081b6156ec75d762e49f0aa3305376/upstox_client/api_client.py#L75 | `self.user_agent = 'Swagger-Codegen/1.0.0/python'` (under the comment `# Set default User-Agent.`) |

UNVERIFIED, so the tool does not claim them: whether the default `requests` User-Agent (`python-requests/x`) is blocked (staff only say "the requests library ... works too"), whether an empty User-Agent or `curl` is blocked, and why four users of the official SDK still report 1010 (t/18912, t/18910, t/18771, t/18826, no staff answer). Full notes: the Video 3 facts file kept with the video material.

Not verified, therefore not in the code: any Kite message for a wrong api_key, the exact query
parameters Kite appends besides request_token (the tool parses `status` and `action` if present
but does not rely on them), and a Kite per-minute limit for non-order endpoints.
