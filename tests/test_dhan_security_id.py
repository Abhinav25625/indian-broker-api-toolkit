import datetime as dt
from pathlib import Path

import pytest

from toolkit import dhan_security_id as d

FIXTURE = Path(__file__).parent / "fixtures" / "scrip_master_sample.csv"


@pytest.fixture(scope="module")
def rows():
    return d.read_rows(FIXTURE)


def test_equity_prefers_eq_series(rows):
    r = d.find_equity(rows, "testco")
    assert r.security_id == "9001" and r.exch_id == "NSE"


def test_equity_other_exchange(rows):
    assert d.find_equity(rows, "TESTCO", exchange="BSE").security_id == "9003"


def test_equity_not_found(rows):
    with pytest.raises(d.NoMatch):
        d.find_equity(rows, "NOPE")


def test_option_lookup(rows):
    assert d.find_option(rows, "demoidx", "2026-12-29", 24000, "ce").security_id == "70001"
    assert d.find_option(rows, "DEMOIDX", "2026-12-29", 24000, "PE").security_id == "70002"
    assert d.find_option(rows, "DEMOIDX", "2027-01-26", 24000.0, "CE").security_id == "70004"


def test_option_no_match_and_ambiguous(rows):
    with pytest.raises(d.NoMatch):
        d.find_option(rows, "DEMOIDX", "2026-12-29", 99999, "CE")
    with pytest.raises(d.AmbiguousMatch) as ei:
        d.find_option(rows, "TESTCO", "2026-12-29", 100, "CE")
    assert "70005" in str(ei.value) and "70006" in str(ei.value)


def test_option_bad_inputs(rows):
    with pytest.raises(ValueError):
        d.find_option(rows, "DEMOIDX", "29-12-2026", 24000, "CE")
    with pytest.raises(ValueError):
        d.find_option(rows, "DEMOIDX", "2026-12-29", 24000, "XX")


def test_future_lookup(rows):
    assert d.find_future(rows, "DEMOIDX", "2026-12-29").security_id == "80001"
    assert d.find_future(rows, "TESTCO", "2026-12-29").security_id == "80002"
    with pytest.raises(d.NoMatch):
        d.find_future(rows, "DEMOIDX", "2027-02-23")


def test_cache_download_once_per_day(tmp_path):
    calls = []
    payload = FIXTURE.read_bytes()

    def fake(url):
        calls.append(url)
        return payload

    day1 = dt.date(2026, 12, 14)
    p1 = d.get_scrip_master(tmp_path, day1, fake)
    p2 = d.get_scrip_master(tmp_path, day1, fake)
    assert p1 == p2 and "2026-12-14" in p1.name and len(calls) == 1
    assert calls == [d.SCRIP_MASTER_URL]
    p3 = d.get_scrip_master(tmp_path, dt.date(2026, 12, 15), fake)
    assert len(calls) == 2 and p3 != p1
    assert not p1.exists()  # yesterday's file is cleaned up


def test_download_rejects_non_csv(tmp_path):
    with pytest.raises(RuntimeError):
        d.get_scrip_master(tmp_path, dt.date(2026, 1, 1), lambda url: b"<html>blocked</html>")


def test_cli(capsys):
    assert d.main(["--csv", str(FIXTURE), "option", "DEMOIDX", "2026-12-29", "24100", "CE"]) == 0
    assert "security_id=70003" in capsys.readouterr().out
    assert d.main(["--csv", str(FIXTURE), "equity", "NOPE"]) == 1
    assert "no instrument found" in capsys.readouterr().err
