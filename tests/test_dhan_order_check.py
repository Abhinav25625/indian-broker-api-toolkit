import json
from pathlib import Path

import pytest

from toolkit import dhan_order_check as c
from toolkit import dhan_security_id as d

FIXTURE = Path(__file__).parent / "fixtures" / "scrip_master_sample.csv"


@pytest.fixture(scope="module")
def rows():
    return d.read_rows(FIXTURE)


def good(**over):
    p = {
        "dhanClientId": "1000000000",
        "correlationId": "demo-1",
        "transactionType": "BUY",
        "exchangeSegment": "NSE_FNO",
        "productType": "INTRADAY",
        "orderType": "MARKET",
        "validity": "DAY",
        "securityId": "70001",
        "quantity": 75,
        "disclosedQuantity": 0,
        "price": 0,
        "triggerPrice": 0,
        "afterMarketOrder": False,
    }
    p.update(over)
    return p


def problems_of(payload, rows=None):
    return c.check_payload(payload, rows)[1]


def test_good_payload_has_no_problems(rows):
    ok, problems, _ = c.check_payload(good(), rows)
    assert problems == []
    assert any("multiple of the lot size" in line for line in ok)


def test_docs_sample_shape_is_clean():
    sample = {
        "dhanClientId": "x", "correlationId": "dhan-docs-test", "transactionType": "BUY",
        "exchangeSegment": "NSE_EQ", "productType": "CNC", "orderType": "MARKET",
        "validity": "DAY", "securityId": "14366", "quantity": 1, "disclosedQuantity": 0,
        "price": 0, "triggerPrice": 0, "afterMarketOrder": False,
    }
    assert problems_of(sample) == []


@pytest.mark.parametrize("field", c.REQUIRED)
def test_each_required_field_is_reported(field):
    p = good()
    del p[field]
    found = problems_of(p)
    assert any(field in line and "DH-905" in line for line in found)


def test_empty_required_field_counts_as_missing():
    assert any("securityId" in x for x in problems_of(good(securityId="")))


@pytest.mark.parametrize(
    "field,value",
    [
        ("transactionType", "Buy"),
        ("exchangeSegment", "NSE_FO"),
        ("productType", "DELIVERY"),
        ("orderType", "SL"),
        ("validity", "GTC"),
        ("amoTime", "CLOSE"),
    ],
)
def test_bad_enum_values(field, value):
    found = problems_of(good(**{field: value}))
    assert any(field in line and "docs allow only" in line for line in found)


def test_lowercase_enum_gets_upper_case_hint():
    assert any("use upper case: BUY" in x for x in problems_of(good(transactionType="buy")))


@pytest.mark.parametrize(
    "field,value",
    [
        ("securityId", 70001),
        ("quantity", "75"),
        ("quantity", 75.0),
        ("quantity", True),
        ("price", "100"),
        ("afterMarketOrder", "false"),
        ("disclosedQuantity", "0"),
    ],
)
def test_wrong_types(field, value):
    found = problems_of(good(**{field: value}))
    assert any(field in line and "docs say" in line for line in found)


def test_correlation_id_rules():
    assert problems_of(good(correlationId="a" * 30)) == []
    assert any("correlationId" in x for x in problems_of(good(correlationId="a" * 31)))
    assert any("correlationId" in x for x in problems_of(good(correlationId="my order")))
    assert any("correlationId" in x for x in problems_of(good(correlationId="a#1")))


def test_stop_loss_needs_trigger():
    assert any("triggerPrice" in x for x in problems_of(good(orderType="STOP_LOSS", price=10)))
    assert problems_of(good(orderType="STOP_LOSS", price=9.5, triggerPrice=10,
                            transactionType="SELL")) == []
    assert any("triggerPrice" in x for x in problems_of(good(orderType="STOP_LOSS_MARKET")))


def test_limit_needs_price():
    assert any("LIMIT needs a price" in x for x in problems_of(good(orderType="LIMIT")))
    assert problems_of(good(orderType="LIMIT", price=101.5)) == []


def test_market_with_price_is_a_problem():
    found = problems_of(good(price=100))
    assert any("keep price as 0" in x and "DH-905" in x for x in found)


def test_sell_stop_loss_price_above_trigger():
    p = good(orderType="STOP_LOSS", transactionType="SELL", price=11, triggerPrice=10)
    assert any("DH-906" in x and "Trigger Price should be greater" in x for x in problems_of(p))


def test_buy_stop_loss_price_below_trigger():
    p = good(orderType="STOP_LOSS", transactionType="BUY", price=9, triggerPrice=10)
    assert any("should be lower than the price" in x for x in problems_of(p))
    p = good(orderType="STOP_LOSS", transactionType="BUY", price=10.5, triggerPrice=10)
    assert problems_of(p) == []


def test_slm_on_option_is_a_problem_with_master(rows):
    p = good(orderType="STOP_LOSS_MARKET", transactionType="SELL", triggerPrice=70)
    assert any("not allowed for the Options" in x for x in problems_of(p, rows))
    fut = good(orderType="STOP_LOSS_MARKET", transactionType="SELL", triggerPrice=70,
               securityId="80001")
    assert problems_of(fut, rows) == []


def test_slm_in_fno_without_master_is_a_note():
    p = good(orderType="STOP_LOSS_MARKET", transactionType="SELL", triggerPrice=70)
    _, problems, notes = c.check_payload(p)
    assert problems == [] and any("STOP_LOSS_MARKET in F&O" in n for n in notes)


def test_bo_product_type_gets_hint():
    found = problems_of(good(productType="BO"))
    assert any("phased out" in x for x in found)


def test_disclosed_quantity_rule():
    assert problems_of(good(quantity=100, disclosedQuantity=40)) == []
    assert any("30%" in x for x in problems_of(good(quantity=100, disclosedQuantity=30)))
    assert any("more than quantity" in x for x in problems_of(good(quantity=75,
                                                                     disclosedQuantity=150)))


def test_amo_time_without_flag_is_a_problem():
    assert any("amoTime" in x for x in problems_of(good(amoTime="OPEN")))
    assert problems_of(good(amoTime="OPEN", afterMarketOrder=True)) == []
    assert problems_of(good(amoTime="")) == []


def test_amo_true_adds_a_note():
    _, problems, notes = c.check_payload(good(afterMarketOrder=True, amoTime="OPEN"))
    assert problems == [] and any("market is open" in n for n in notes)


def test_unknown_field_is_a_note():
    _, problems, notes = c.check_payload(good(SecurityID="1"))
    assert problems == [] and any("SecurityID" in n for n in notes)


def test_quantity_not_multiple_of_lot(rows):
    found = problems_of(good(quantity=100), rows)
    assert any("lot size 75" in x and "DH-905" in x for x in found)


def test_zero_or_negative_quantity():
    assert any("positive" in x for x in problems_of(good(quantity=0)))


def test_security_id_wrong_segment(rows):
    found = problems_of(good(exchangeSegment="NSE_EQ"), rows)
    assert any("NSE/D" in x and "not NSE/E" in x for x in found)


def test_security_id_unknown(rows):
    assert any("not in today's Dhan scrip master" in x for x in problems_of(good(securityId="1"),
                                                                              rows))


def test_equity_lot_size_one_is_not_enforced(rows):
    p = good(exchangeSegment="NSE_EQ", productType="CNC", securityId="9001", quantity=7)
    assert problems_of(p, rows) == []


def test_without_rows_master_checks_are_skipped():
    _, problems, notes = c.check_payload(good(quantity=100))
    assert problems == [] and any("skipped" in n for n in notes)


def test_parse_fields():
    out = c.parse_fields(["quantity=75", "afterMarketOrder=false", "securityId=\"70001\"",
                          "orderType=MARKET"])
    assert out == {"quantity": 75, "afterMarketOrder": False, "securityId": "70001",
                   "orderType": "MARKET"}
    with pytest.raises(ValueError):
        c.parse_fields(["nope"])


def test_example_bad_is_broken_and_offline(capsys):
    rc = c.main(["--example-bad"])
    out = capsys.readouterr().out
    assert rc == 1
    assert "PROBLEM:" in out and "OK:" in out
    order = [out.index(k) for k in ("orderType MARKET with price", "productType is 'INTRA'",
                                    "amoTime is set", "correlationId", "lot size 75")]
    assert order == sorted(order)
    assert "securityId is" not in out and "the docs say int" not in out
    assert out.rstrip().endswith("5 problem(s) found. Fix these before sending.")


def test_cli_file_and_exit_code(tmp_path, capsys):
    f = tmp_path / "o.json"
    f.write_text(json.dumps(good()))
    assert c.main([str(f), "--csv", str(FIXTURE)]) == 0
    assert "No problems" in capsys.readouterr().out
    f.write_text(json.dumps(good(quantity=100)))
    assert c.main([str(f), "--csv", str(FIXTURE)]) == 1


def test_cli_bad_json_and_non_object(tmp_path, capsys):
    f = tmp_path / "o.json"
    f.write_text("[1]")
    assert c.main([str(f)]) == 2
    f.write_text("{oops")
    assert c.main([str(f)]) == 2
    capsys.readouterr()


def test_cli_stdin(monkeypatch, capsys):
    import io
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(good())))
    assert c.main(["-", "--offline-skip-master"]) == 0


def test_token_never_printed(capsys):
    p = good()
    p["access-token"] = "SECRET-TOKEN-VALUE"
    c.run(p, None)
    assert "SECRET-TOKEN-VALUE" not in capsys.readouterr().out


def test_lot_size_flag_without_master():
    _, problems, _ = c.check_payload(good(quantity=70), None, lot_size=75)
    assert any("lot size 75" in x and "45959" in x for x in problems)
    ok, problems, _ = c.check_payload(good(quantity=150), None, lot_size=75)
    assert problems == [] and any("multiple of the lot size 75" in x for x in ok)


def test_lot_size_cli(capsys):
    args = ["--offline-skip-master", "--lot-size", "75", "--field", "quantity=70"]
    f = ["transactionType=BUY", "exchangeSegment=NSE_FNO", "productType=MARGIN",
         "orderType=MARKET", "validity=DAY", "securityId=\"70001\""]
    assert c.main(args + [x for p in f for x in ("--field", p)]) == 1
    assert "lot size 75" in capsys.readouterr().out


def test_intra_hint():
    assert any("INTRADAY" in x and "39052" in x for x in problems_of(good(productType="INTRA")))
