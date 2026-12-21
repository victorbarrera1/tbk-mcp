import pytest

from tbk_mcp import config
from tbk_mcp.client import WebpayClient


def test_integration_by_default():
    s = config.load({})
    assert s.environment == "integration" and s.commerce_code == "597055555532"
    assert "api_key_secret" not in s.describe()


def test_production_needs_credentials():
    with pytest.raises(config.ConfigError):
        config.load({"TBK_ENV": "production"})


def test_production_refuses_integration_credentials():
    with pytest.raises(config.ConfigError, match="integration credentials"):
        config.load({"TBK_ENV": "production", "TBK_COMMERCE_CODE": "597055555532", "TBK_API_KEY_SECRET": "x" * 64})


def test_production_blocks_money_moving_calls_unless_allowed():
    env = {"TBK_ENV": "production", "TBK_COMMERCE_CODE": "597012345678", "TBK_API_KEY_SECRET": "a" * 64}
    c = WebpayClient(config.load(env))
    for call in (
        lambda: c.create("o", "s", 1000, "https://t.cl/r"),
        lambda: c.commit("a" * 64),
        lambda: c.refund("a" * 64, 100),
        lambda: c.capture("a" * 64, "o", "1", 100),
    ):
        with pytest.raises(config.ProductionBlocked):
            call()
    allowed = config.load(env | {"TBK_ALLOW_PRODUCTION_WRITES": "yes"})
    assert allowed.allow_production_writes


def test_production_rejects_http_return_url():
    env = {"TBK_ENV": "production", "TBK_COMMERCE_CODE": "597012345678", "TBK_API_KEY_SECRET": "a" * 64,
           "TBK_ALLOW_PRODUCTION_WRITES": "yes", "TBK_HOST": "http://127.0.0.1:9"}  # fmt: skip
    from tbk_mcp.client import ValidationError

    with pytest.raises(ValidationError, match="https"):
        WebpayClient(config.load(env)).create("o", "s", 1000, "http://tienda.cl/r")


def test_bad_env():
    with pytest.raises(config.ConfigError):
        config.load({"TBK_ENV": "staging"})
