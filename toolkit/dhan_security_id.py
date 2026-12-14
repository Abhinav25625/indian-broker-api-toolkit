"""Look up Dhan security IDs from the official scrip master CSV.

Self-contained, standard library only. The detailed scrip master is downloaded on demand and
cached with the date in the file name (re-downloaded at most once per day).

    python -m toolkit.dhan_security_id equity RELIANCE
    python -m toolkit.dhan_security_id option NIFTY 2026-12-29 24000 CE
    python -m toolkit.dhan_security_id future NIFTY 2026-12-29

Column names (EXCH_ID, SEGMENT, SECURITY_ID, INSTRUMENT, UNDERLYING_SYMBOL, SYMBOL_NAME,
DISPLAY_NAME, SERIES, LOT_SIZE, SM_EXPIRY_DATE, STRIKE_PRICE, OPTION_TYPE) are from Dhan's
documented "detailed" instrument list; see SOURCES.md.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import os
import ssl
import sys
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

SCRIP_MASTER_URL = "https://images.dhan.co/api-data/api-scrip-master-detailed.csv"
OPTION_INSTRUMENTS = ("OPTIDX", "OPTSTK")
FUTURE_INSTRUMENTS = ("FUTIDX", "FUTSTK")


class LookupFailed(LookupError):
    """Base class for lookup problems."""


class NoMatch(LookupFailed):
    """Nothing in the scrip master matched."""


class AmbiguousMatch(LookupFailed):
    """More than one row matched; the message lists the candidates."""


@dataclass(frozen=True)
class Instrument:
    security_id: str
    exch_id: str
    segment: str
    instrument: str
    underlying_symbol: str
    symbol_name: str
    display_name: str
    lot_size: str
    expiry: str
    strike: str
    option_type: str

    def __str__(self) -> str:
        extra = f" exp {self.expiry}" if self.expiry else ""
        if self.option_type and self.option_type != "XX":
            extra += f" {_num(self.strike)} {self.option_type}"
        return f"{self.security_id}  {self.exch_id}/{self.instrument}  {self.display_name}{extra}"


def _num(text: str) -> str:
    """'20000.00000' -> '20000', '65.0' -> '65'; anything unparsable is returned as is."""
    try:
        return f"{float(text):g}"
    except ValueError:
        return text


def _to_instrument(row: dict[str, str]) -> Instrument:
    return Instrument(
        security_id=row.get("SECURITY_ID", "").strip(),
        exch_id=row.get("EXCH_ID", "").strip(),
        segment=row.get("SEGMENT", "").strip(),
        instrument=row.get("INSTRUMENT", "").strip(),
        underlying_symbol=row.get("UNDERLYING_SYMBOL", "").strip(),
        symbol_name=row.get("SYMBOL_NAME", "").strip(),
        display_name=row.get("DISPLAY_NAME", "").strip(),
        lot_size=row.get("LOT_SIZE", "").strip(),
        expiry=row.get("SM_EXPIRY_DATE", "").strip()[:10],
        strike=row.get("STRIKE_PRICE", "").strip(),
        option_type=row.get("OPTION_TYPE", "").strip(),
    )


def _pick(rows: Iterable[dict[str, str]], what: str) -> Instrument:
    found = [_to_instrument(r) for r in rows]
    if not found:
        raise NoMatch(f"no instrument found for {what}")
    if len(found) > 1:
        sample = "\n  ".join(str(i) for i in found[:10])
        more = f"\n  ... and {len(found) - 10} more" if len(found) > 10 else ""
        raise AmbiguousMatch(f"{len(found)} instruments match {what}; be more specific:\n  "
                             f"{sample}{more}")
    return found[0]


def _same(a: str, b: str) -> bool:
    return a.strip().upper() == b.strip().upper()


def find_equity(rows: Iterable[dict[str, str]], symbol: str, exchange: str = "NSE") -> Instrument:
    """Cash-market equity by symbol. If several rows match, rows with SERIES == EQ win."""
    cands = [
        r for r in rows
        if _same(r.get("INSTRUMENT", ""), "EQUITY")
        and _same(r.get("EXCH_ID", ""), exchange)
        and any(_same(r.get(c, ""), symbol)
                for c in ("UNDERLYING_SYMBOL", "SYMBOL_NAME", "DISPLAY_NAME"))
    ]
    if len(cands) > 1:
        eq = [r for r in cands if _same(r.get("SERIES", ""), "EQ")]
        cands = eq or cands
    return _pick(cands, f"equity {symbol.upper()} on {exchange.upper()}")


def _parse_expiry(expiry: str) -> str:
    try:
        return dt.date.fromisoformat(expiry).isoformat()
    except ValueError:
        raise ValueError(f"expiry must be YYYY-MM-DD, got {expiry!r}") from None


def find_option(
    rows: Iterable[dict[str, str]],
    underlying: str,
    expiry: str,
    strike: float,
    option_type: str,
    exchange: str = "NSE",
) -> Instrument:
    """Index or stock option by underlying symbol, expiry (YYYY-MM-DD), strike and CE/PE."""
    expiry = _parse_expiry(expiry)
    option_type = option_type.upper()
    if option_type not in ("CE", "PE"):
        raise ValueError("option_type must be CE or PE")
    cands = [
        r for r in rows
        if r.get("INSTRUMENT", "").strip() in OPTION_INSTRUMENTS
        and _same(r.get("EXCH_ID", ""), exchange)
        and _same(r.get("UNDERLYING_SYMBOL", ""), underlying)
        and r.get("SM_EXPIRY_DATE", "").strip()[:10] == expiry
        and _same(r.get("OPTION_TYPE", ""), option_type)
        and _num_equal(r.get("STRIKE_PRICE", ""), strike)
    ]
    return _pick(cands, f"{underlying.upper()} {expiry} {strike:g} {option_type}")


def find_future(
    rows: Iterable[dict[str, str]], underlying: str, expiry: str, exchange: str = "NSE"
) -> Instrument:
    """Index or stock future by underlying symbol and expiry (YYYY-MM-DD)."""
    expiry = _parse_expiry(expiry)
    cands = [
        r for r in rows
        if r.get("INSTRUMENT", "").strip() in FUTURE_INSTRUMENTS
        and _same(r.get("EXCH_ID", ""), exchange)
        and _same(r.get("UNDERLYING_SYMBOL", ""), underlying)
        and r.get("SM_EXPIRY_DATE", "").strip()[:10] == expiry
    ]
    return _pick(cands, f"{underlying.upper()} future {expiry}")


def _num_equal(text: str, value: float) -> bool:
    try:
        return abs(float(text) - float(value)) < 1e-6
    except ValueError:
        return False


# ---- download + cache -------------------------------------------------------------------


def default_cache_dir() -> Path:
    env = os.environ.get("DHAN_SCRIP_CACHE")
    return Path(env) if env else Path.home() / ".cache" / "indian-broker-api-toolkit"


def cache_path(cache_dir: Path, today: dt.date | None = None) -> Path:
    today = today or dt.date.today()
    return cache_dir / f"api-scrip-master-detailed-{today.isoformat()}.csv"


def _ssl_context() -> ssl.SSLContext:
    """Default verified context; uses certifi's CA bundle when it is installed."""
    try:
        import certifi  # optional
    except ImportError:
        return ssl.create_default_context()
    return ssl.create_default_context(cafile=certifi.where())


def _http_download(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "indian-broker-api-toolkit"})
    try:
        with urllib.request.urlopen(req, timeout=60, context=_ssl_context()) as resp:  # noqa: S310
            return resp.read()
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, ssl.SSLCertVerificationError):
            raise OSError(
                "certificate check failed while downloading the scrip master. Your Python has "
                "no CA certificates: run 'pip install certifi', or on macOS with the python.org "
                "installer run 'Install Certificates.command' from the Python folder."
            ) from exc
        raise


def get_scrip_master(
    cache_dir: Path | None = None,
    today: dt.date | None = None,
    download: Callable[[str], bytes] = _http_download,
) -> Path:
    """Return the path of today's cached CSV, downloading it first if needed."""
    cache_dir = cache_dir or default_cache_dir()
    path = cache_path(cache_dir, today)
    if path.exists() and path.stat().st_size > 0:
        return path
    data = download(SCRIP_MASTER_URL)
    if not data.lstrip().startswith(b"EXCH_ID"):
        raise RuntimeError("downloaded file does not look like the Dhan detailed scrip master")
    cache_dir.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)
    for old in cache_dir.glob("api-scrip-master-detailed-*.csv"):
        if old != path:
            old.unlink(missing_ok=True)
    return path


def read_rows(path: Path) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


# ---- CLI --------------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="python -m toolkit.dhan_security_id",
        description="Look up Dhan security IDs from the official scrip master "
        "(downloaded on demand, cached per day).",
    )
    p.add_argument("--csv", type=Path, help="use this local scrip master instead of downloading")
    p.add_argument("--exchange", default="NSE", help="exchange id, default NSE")
    sub = p.add_subparsers(dest="kind", required=True)
    e = sub.add_parser("equity", help="equity by symbol")
    e.add_argument("symbol")
    o = sub.add_parser("option", help="option by underlying, expiry, strike, CE/PE")
    o.add_argument("underlying")
    o.add_argument("expiry", help="YYYY-MM-DD")
    o.add_argument("strike", type=float)
    o.add_argument("option_type", choices=["CE", "PE", "ce", "pe"])
    f = sub.add_parser("future", help="future by underlying and expiry")
    f.add_argument("underlying")
    f.add_argument("expiry", help="YYYY-MM-DD")
    args = p.parse_args(argv)

    try:
        path = args.csv or get_scrip_master()
        rows = read_rows(path)
        if args.kind == "equity":
            result = find_equity(rows, args.symbol, args.exchange)
        elif args.kind == "option":
            result = find_option(rows, args.underlying, args.expiry, args.strike,
                                 args.option_type, args.exchange)
        else:
            result = find_future(rows, args.underlying, args.expiry, args.exchange)
    except (LookupFailed, ValueError, OSError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(result)
    print(f"security_id={result.security_id} lot_size={_num(result.lot_size)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
