import hashlib

import pytest

from toolkit import kite_login_check as k


def test_mask_hides_middle_and_short_values():
    assert k.mask("abcdefghij") == "ab******ij"
    assert k.mask("abc") == "***"
    assert "cdef" not in k.mask("abcdefghij")


@pytest.mark.parametrize(
    "value,fragment",
    [
        (None, "not set"),
        ("", "not set"),
        ("abc\n", "newline"),
        (" abc123", "leading or trailing"),
        ("abc 123", "inside"),
        ('"abc123"', "quote"),
        ("<your_key>", "placeholder"),
        ("your_api_key", "placeholder"),
        ("abc-123", "other than letters"),
    ],
)
def test_check_value_flags_problems(value, fragment):
    assert any(fragment in p for p in k.check_value("X", value))


def test_check_value_clean():
    assert k.check_value("X", "abc123XYZ") == []


def test_check_value_never_echoes_value():
    problems = k.check_value("X", "supersecret value")
    assert all("supersecret" not in p for p in problems)


def test_login_url():
    assert k.login_url(" abc ") == "https://kite.zerodha.com/connect/login?v=3&api_key=abc"


def test_checksum_matches_documented_formula():
    expected = hashlib.sha256(b"keyTOKENsecret").hexdigest()
    assert k.compute_checksum("key", "TOKEN", "secret") == expected
    # order matters
    assert k.compute_checksum("key", "secret", "TOKEN") != expected


def test_parse_redirect_full_url():
    url = "https://example.com/cb?request_token=AbC123&action=login&status=success"
    assert k.parse_redirect(url) == {
        "request_token": "AbC123", "status": "success", "action": "login"}


def test_parse_redirect_variants():
    assert k.parse_redirect("request_token=T1&status=success")["request_token"] == "T1"
    assert k.parse_redirect("  'https://x.y/?request_token=T2'  ")["request_token"] == "T2"
    assert k.parse_redirect("T3") == {"request_token": "T3"}
    assert k.parse_redirect("https://x.y/?request_token=T4&other=1") == {"request_token": "T4"}


@pytest.mark.parametrize("bad", ["", "   ", "https://x.y/?status=success", "a=b"])
def test_parse_redirect_errors(bad):
    with pytest.raises(ValueError):
        k.parse_redirect(bad)


def test_explain_known_messages():
    for msg in ("Invalid `checksum`.", "Invalid checksum.", "TokenException: Invalid checksum"):
        cause, fix = k.explain_error("TokenException", msg)
        assert "SHA-256" in cause and "api_secret" in fix
    cause, _ = k.explain_error(None, "Token is invalid or has expired.")
    assert "few minutes" in cause


def test_explain_generic_token_exception_and_unknown():
    assert k.explain_error("TokenException", "something new") == k.GENERIC_TOKEN_EXCEPTION
    assert k.explain_error("GeneralException", "something new") is None


def test_offline_run_makes_no_network_call(monkeypatch, capsys):
    monkeypatch.setenv("KITE_API_KEY", "abcdefgh12345678")
    monkeypatch.setenv("KITE_API_SECRET", "topsecretvalue99")

    def boom(*a, **kw):
        raise AssertionError("network/SDK must not be touched offline")

    monkeypatch.setattr(k, "_live_exchange", boom)
    rc = k.main(["--offline", "--no-prompt", "--redirect-url",
                 "https://x.y/?request_token=TOKEN12345&status=success&action=login"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "topsecretvalue99" not in out
    # the public api_key appears only inside the login URL; elsewhere it is masked
    assert out.count("abcdefgh12345678") == 1
    assert "ab************78" in out
    assert "TOKEN12345" not in out
    prefix = hashlib.sha256(b"abcdefgh12345678TOKEN12345topsecretvalue99").hexdigest()[:8]
    assert prefix in out
    assert "connect/login?v=3&api_key=abcdefgh12345678" in out


def test_missing_env_returns_error(monkeypatch, capsys):
    monkeypatch.delenv("KITE_API_KEY", raising=False)
    monkeypatch.delenv("KITE_API_SECRET", raising=False)
    assert k.main(["--offline", "--no-prompt"]) == 1
    assert "not set" in capsys.readouterr().out


def test_live_step_maps_sdk_error(monkeypatch, capsys):
    import sys
    import types

    class TokenException(Exception):
        pass

    class FakeKite:
        def __init__(self, api_key):
            pass

        def generate_session(self, request_token, api_secret):
            raise TokenException("Invalid `checksum`.")

    monkeypatch.setitem(sys.modules, "kiteconnect", types.SimpleNamespace(KiteConnect=FakeKite))
    k._live_exchange("key", "tok", "sec")
    out = capsys.readouterr().out
    assert "Likely cause" in out and "SHA-256" in out


def test_live_step_unknown_error_prints_raw_and_checklist(monkeypatch, capsys):
    import sys
    import types

    class FakeKite:
        def __init__(self, api_key):
            pass

        def generate_session(self, request_token, api_secret):
            raise RuntimeError("brand new message")

    monkeypatch.setitem(sys.modules, "kiteconnect", types.SimpleNamespace(KiteConnect=FakeKite))
    k._live_exchange("key", "tok", "sec")
    out = capsys.readouterr().out
    assert "brand new message" in out and "checklist" in out.lower()


def test_explain_flag(capsys):
    assert k.main(["--explain", "Invalid checksum."]) == 0
    assert "SHA-256" in capsys.readouterr().out
