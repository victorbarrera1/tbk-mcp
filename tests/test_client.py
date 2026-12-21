import pytest

from tbk_mcp import config
from tbk_mcp.client import TransbankError, ValidationError, WebpayClient


def client():
    return WebpayClient(config.load())


def test_full_flow_create_pay_commit_refund(tbk):
    c = client()
    res = c.create("orden-1", "sesion-1", 15000, "https://tienda.cl/retorno")
    assert len(res["token"]) == 64 and res["url"].endswith("/initTransaction")
    assert c.status(res["token"])["status"] == "INITIALIZED"
    tbk.pay(res["token"])
    committed = c.commit(res["token"])
    assert committed["response_code"] == 0 and committed["status"] == "AUTHORIZED"
    refund = c.refund(res["token"], 15000)
    assert refund["type"] == "NULLIFIED"
    assert c.status(res["token"])["status"] == "NULLIFIED"


def test_commit_before_paying_is_an_error_from_transbank(tbk):
    c = client()
    token = c.create("orden-2", "s", 1000, "https://tienda.cl/r")["token"]
    with pytest.raises(TransbankError) as e:
        c.commit(token)
    assert e.value.status == 422 and "Invalid status" in e.value.message


def test_sends_integration_credentials(tbk):
    client().create("orden-3", "s", 1000, "https://tienda.cl/r")
    method, path, body = tbk.requests[-1]
    assert method == "POST" and path.endswith("/v1.2/transactions")
    assert body == {"buy_order": "orden-3", "session_id": "s", "amount": 1000, "return_url": "https://tienda.cl/r"}


@pytest.mark.parametrize(
    "kwargs,msg",
    [
        ({"amount": 1000.5}, "whole number"),
        ({"amount": 0}, "greater than zero"),
        ({"buy_order": "x" * 27}, "1-26"),
        ({"buy_order": "orden con espacios"}, "1-26"),
        ({"session_id": "s" * 62}, "1-61"),
        ({"return_url": "tienda.cl/r"}, "http"),
    ],
)
def test_validation_before_sending(tbk, kwargs, msg):
    args = {"buy_order": "ok-1", "session_id": "s", "amount": 1000, "return_url": "https://t.cl/r"} | kwargs
    with pytest.raises(ValidationError, match=msg):
        client().create(**args)
    assert tbk.requests == []


def test_bad_token_is_caught_locally(tbk):
    with pytest.raises(ValidationError):
        client().status("not-a-token")


def test_mall_flow(tbk):
    c = client()
    details = [
        {"amount": 1000, "commerce_code": "597055555536", "buy_order": "t1-1"},
        {"amount": 2500, "commerce_code": "597055555537", "buy_order": "t2-1"},
    ]
    res = c.mall_create("mall-1", "s", "https://tienda.cl/r", details)
    assert tbk.requests[-1][2]["details"][1]["amount"] == 2500
    tbk.pay(res["token"])
    out = c.mall_commit(res["token"])
    assert [d["status"] for d in out["details"]] == ["AUTHORIZED", "AUTHORIZED"]


def test_capture(tbk):
    c = client()
    token = c.create("orden-4", "s", 1000, "https://t.cl/r")["token"]
    tbk.pay(token)
    c.commit(token)
    assert c.capture(token, "orden-4", "1213", 1000)["captured_amount"] == 1000


def test_unreachable_host(monkeypatch):
    monkeypatch.setenv("TBK_HOST", "http://127.0.0.1:9")
    with pytest.raises(TransbankError) as e:
        WebpayClient(config.load(), timeout=2).status("a" * 64)
    assert e.value.status is None
