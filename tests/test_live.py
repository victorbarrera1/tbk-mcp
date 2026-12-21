"""Checks against Transbank's real integration environment.

Skipped unless TBK_LIVE=1. CI runs them on every push, since GitHub's runners can reach
webpay3gint.transbank.cl. They use only the public integration credentials.
"""

import os
import time

import pytest

from tbk_mcp import config
from tbk_mcp.client import TransbankError, WebpayClient

pytestmark = pytest.mark.skipif(os.environ.get("TBK_LIVE") != "1", reason="set TBK_LIVE=1 to call Transbank")


@pytest.fixture
def live(monkeypatch):
    for var in ("TBK_HOST", "TBK_ENV", "TBK_COMMERCE_CODE", "TBK_API_KEY_SECRET", "TBK_MALL_COMMERCE_CODE"):
        monkeypatch.delenv(var, raising=False)
    return WebpayClient(config.load())


def test_create_and_status_on_integration(live):
    order = f"ci-{int(time.time())}"
    res = live.create(order, "ci-session", 1000, "https://example.com/webpay/return")
    assert len(res["token"]) == 64
    assert res["url"].startswith("https://webpay3gint.transbank.cl/")
    status = live.status(res["token"])
    assert status["buy_order"] == order and status["status"] == "INITIALIZED" and status["amount"] == 1000


def test_commit_without_payment_is_rejected(live):
    res = live.create(f"ci-c-{int(time.time())}", "ci-session", 1000, "https://example.com/r")
    with pytest.raises(TransbankError) as e:
        live.commit(res["token"])
    assert e.value.status in (400, 422)


def test_mall_create_on_integration(live):
    stamp = int(time.time())
    details = [
        {"amount": 1000, "commerce_code": "597055555536", "buy_order": f"ci-t1-{stamp}"},
        {"amount": 2000, "commerce_code": "597055555537", "buy_order": f"ci-t2-{stamp}"},
    ]
    res = live.mall_create(f"ci-m-{stamp}", "ci-session", "https://example.com/r", details)
    assert len(res["token"]) == 64
    status = live.mall_status(res["token"])
    assert status["buy_order"] == f"ci-m-{stamp}"
