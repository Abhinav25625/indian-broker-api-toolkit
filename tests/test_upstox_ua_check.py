import io
import re
import urllib.request
from contextlib import redirect_stdout

import pytest

from toolkit import upstox_ua_check as u

try:
    import requests  # noqa: F401
    HAVE_REQUESTS = True
except ImportError:
    HAVE_REQUESTS = False


@pytest.fixture(scope="module")
def url():
    with u.echo_server() as server_url:
        yield server_url


def test_server_binds_loopback_only(url):
    assert url.startswith("http://127.0.0.1:")


def test_urllib_default_ua_is_python_urllib(url):
    ua = u.ua_via_urllib(url)
    assert re.fullmatch(r"Python-urllib/3\.\d+", ua)
    assert u.verdict(ua) == "staff named this as blocked"


def test_urllib_fix_sends_descriptive_ua(url):
    assert u.ua_via_urllib(url, {"User-Agent": "MyApp/1.0"}) == "MyApp/1.0"


@pytest.mark.skipif(not HAVE_REQUESTS, reason="requests not installed")
def test_requests_default_and_fix(url):
    assert u.ua_via_requests(url).startswith("python-requests/")
    assert u.ua_via_requests(url, {"User-Agent": "MyApp/1.0"}) == "MyApp/1.0"


def test_requests_default_is_not_called_blocked(url):
    # No staff post says whether the default requests UA is blocked: the verdict must not claim it.
    note = u.verdict("python-requests/2.32.5")
    assert "blocked" not in note and "unverified" in note


def test_verdict_edge_cases():
    assert u.verdict(None) == "no User-Agent seen"
    assert u.verdict("") == "no User-Agent seen"
    assert u.verdict("MyApp/1.0") == "descriptive: the fix"


def test_observe_returns_four_rows(url):
    rows = u.observe(url)
    assert [r[0] for r in rows] == [
        "urllib, default", "requests, default", "urllib, with the fix", "requests, with the fix"]
    assert rows[0][1].startswith("Python-urllib/")
    assert rows[2][1] == "MyApp/1.0"


def test_refuses_non_local_url():
    with pytest.raises(ValueError):
        u.ua_via_urllib("https://api.upstox.com/v2/user/profile")
    with pytest.raises(ValueError):
        u.ua_via_requests("https://api.upstox.com/v2/user/profile")


def test_snippets_compile_and_carry_the_fix():
    for name in ("urllib", "requests"):
        code = u.snippet(name)
        compile(code, name, "exec")
        assert '"User-Agent": "MyApp/1.0"' in code
        assert "YOUR_ACCESS_TOKEN" in code   # dummy only


def test_urllib_snippet_really_sends_the_header(url):
    ns = {"url": url}
    code = u.SNIPPET_URLLIB
    captured = {}
    real = urllib.request.urlopen

    def fake(req, *a, **k):
        captured["ua"] = req.get_header("User-agent")
        return real(req, *a, **k)

    urllib.request.urlopen = fake
    try:
        exec(code, ns)
    finally:
        urllib.request.urlopen = real
    assert captured["ua"] == "MyApp/1.0"


def run_main(*args):
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = u.main(list(args))
    return rc, buf.getvalue()


def test_demo_fits_100_columns_and_never_names_a_real_token():
    rc, out = run_main("--demo")
    assert rc == 0
    assert max(len(line) for line in out.splitlines()) <= 100
    assert "Python-urllib/" in out and "MyApp/1.0" in out
    assert "Authorization" in out and "YOUR_ACCESS_TOKEN" in out


def test_full_run_lists_sources_and_unverified_note():
    rc, out = run_main()
    assert rc == 0
    assert "community.upstox.com/t/18287" in out
    assert "Not verified" in out


def test_snippet_flag_prints_only_the_snippet():
    rc, out = run_main("--snippet", "urllib")
    assert rc == 0 and out == u.SNIPPET_URLLIB
