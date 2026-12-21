"""Environments and credentials.

Integration credentials are the public test values Transbank publishes for every
developer. Production credentials only come from environment variables, and
anything that moves money in production stays off unless explicitly allowed.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

INTEGRATION_HOST = "https://webpay3gint.transbank.cl"
PRODUCTION_HOST = "https://webpay3g.transbank.cl"
API_PATH = "/rswebpaytransaction/api/webpay/v1.2"

# Published by Transbank for the integration environment (transbankdevelopers.cl).
INTEGRATION_API_KEY_SECRET = "579B532A7440BB0C9079DED94D31EA1615BACEB56610332264630D42D0A36B1C"
INTEGRATION_CODES = {
    "webpay_plus": "597055555532",
    "webpay_plus_deferred": "597055555540",
    "webpay_plus_mall": "597055555535",
    "webpay_plus_mall_store_1": "597055555536",
    "webpay_plus_mall_store_2": "597055555537",
    "webpay_plus_mall_deferred": "597055555581",
    "webpay_plus_mall_deferred_store_1": "597055555582",
    "webpay_plus_mall_deferred_store_2": "597055555583",
}
ALL_INTEGRATION_CODES = frozenset(INTEGRATION_CODES.values())


class ConfigError(RuntimeError):
    """The environment variables don't describe a usable setup."""


class ProductionBlocked(RuntimeError):
    """A money-moving call in production without TBK_ALLOW_PRODUCTION_WRITES."""


@dataclass(frozen=True)
class Settings:
    environment: str  # "integration" or "production"
    host: str
    commerce_code: str
    api_key_secret: str
    mall_commerce_code: str
    allow_production_writes: bool = False

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    def base_url(self) -> str:
        return self.host.rstrip("/") + API_PATH

    def describe(self) -> dict:
        """Safe summary: never includes the secret."""
        return {
            "environment": self.environment,
            "host": self.host,
            "commerce_code": self.commerce_code,
            "mall_commerce_code": self.mall_commerce_code,
            "production_writes_allowed": self.allow_production_writes,
        }


def load(env: dict[str, str] | None = None) -> Settings:
    """Read settings from ``TBK_*`` environment variables.

    ``TBK_ENV``                       integration (default) or production
    ``TBK_COMMERCE_CODE``             your Webpay Plus commerce code (production)
    ``TBK_MALL_COMMERCE_CODE``        your Mall commerce code (production, optional)
    ``TBK_API_KEY_SECRET``            your secret key (production)
    ``TBK_ALLOW_PRODUCTION_WRITES``   "yes" to allow create, commit, refund and capture
    ``TBK_HOST``                      override the host (tests and proxies)
    """
    e = os.environ if env is None else env
    environment = e.get("TBK_ENV", "integration").strip().lower()
    if environment not in ("integration", "production"):
        raise ConfigError("TBK_ENV must be 'integration' or 'production'")
    if environment == "integration":
        return Settings(
            environment="integration",
            host=e.get("TBK_HOST", INTEGRATION_HOST),
            commerce_code=e.get("TBK_COMMERCE_CODE", INTEGRATION_CODES["webpay_plus"]),
            api_key_secret=e.get("TBK_API_KEY_SECRET", INTEGRATION_API_KEY_SECRET),
            mall_commerce_code=e.get("TBK_MALL_COMMERCE_CODE", INTEGRATION_CODES["webpay_plus_mall"]),
        )
    code = e.get("TBK_COMMERCE_CODE", "").strip()
    secret = e.get("TBK_API_KEY_SECRET", "").strip()
    if not code or not secret:
        raise ConfigError("production needs TBK_COMMERCE_CODE and TBK_API_KEY_SECRET")
    if code in ALL_INTEGRATION_CODES or secret == INTEGRATION_API_KEY_SECRET:
        raise ConfigError("production is configured with integration credentials")
    return Settings(
        environment="production",
        host=e.get("TBK_HOST", PRODUCTION_HOST),
        commerce_code=code,
        api_key_secret=secret,
        mall_commerce_code=e.get("TBK_MALL_COMMERCE_CODE", "").strip(),
        allow_production_writes=e.get("TBK_ALLOW_PRODUCTION_WRITES", "").lower() in ("1", "yes", "true"),
    )
