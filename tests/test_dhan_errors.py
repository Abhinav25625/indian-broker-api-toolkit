import pytest

from toolkit import dhan_errors as e


@pytest.mark.parametrize("raw", ["DH-905", "dh-905", "DH905", "905", 905])
def test_normalise_trading_codes(raw):
    assert e.explain(raw).code == "DH-905"


def test_official_wording_preserved():
    assert e.explain("DH-904").official == "Too many requests — try throttling API calls"
    assert e.explain("DH-901").kind == "Invalid Authentication"


def test_data_codes_not_confused_with_trading():
    assert e.explain(805).code == "805"
    assert "Too many requests" in e.explain("805").official
    assert e.explain(813).official == "Invalid SecurityId"


def test_all_documented_codes_present():
    for n in range(901, 911):
        assert f"DH-{n}" in e.ERRORS
    for n in (800, 804, 805, 806, 807, 808, 809, 810, 811, 812, 813, 814):
        assert str(n) in e.ERRORS
    assert all(info.checks for info in e.ERRORS.values())


def test_unknown_code():
    with pytest.raises(KeyError):
        e.explain("DH-999")


def test_explain_response():
    body = {"errorType": "Order_Error", "errorCode": "DH-906", "errorMessage": "x"}
    assert e.explain_response(body).kind == "Order Error"


def test_cli(capsys):
    assert e.main(["DH-905"]) == 0
    out = capsys.readouterr().out
    assert "Official:" in out and "Check:" in out
    assert e.main(["DH-999"]) == 1
    assert e.main(["--list"]) == 0
