"""Small client for the Webpay Plus REST API v1.2 (standard library only)."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Any

from .config import ProductionBlocked, Settings

BUY_ORDER_RE = re.compile(r"^[A-Za-z0-9|_=&%.,~:/?[+!@()>-]{1,26}$")
TOKEN_RE = re.compile(r"^[0-9a-f]{64}$")


class TransbankError(RuntimeError):
    """Transbank answered with an error, or the request never got an answer."""

    def __init__(self, status: int | None, message: str, body: Any = None) -> None:
        super().__init__(f"{status or 'network'}: {message}")
        self.status = status
        self.message = message
        self.body = body


class ValidationError(ValueError):
    """The request would be rejected by Transbank; caught before sending it."""


def _check_amount(amount: Any) -> int:
    if isinstance(amount, bool) or not isinstance(amount, int):
        if isinstance(amount, float) and amount.is_integer():
            amount = int(amount)
        else:
            raise ValidationError("amount must be a whole number of pesos (CLP has no decimals)")
    if amount <= 0:
        raise ValidationError("amount must be greater than zero")
    if len(str(amount)) > 17:
        raise ValidationError("amount is longer than 17 digits")
    return amount


def _check_buy_order(value: str, field: str = "buy_order") -> str:
    if not BUY_ORDER_RE.match(value or ""):
        raise ValidationError(f"{field} must be 1-26 characters of letters, digits or |_=&%.,~:/?[+!@()>-")
    return value


def _check_token(token: str) -> str:
    if not TOKEN_RE.match(token or ""):
        raise ValidationError("token must be the 64-character hexadecimal token from create")
    return token


def _check_commerce_code(code: str) -> str:
    if not re.fullmatch(r"\d{12}", code or ""):
        raise ValidationError("commerce_code must have 12 digits")
    return code


class WebpayClient:
    def __init__(self, settings: Settings, timeout: float = 30.0) -> None:
        self.settings = settings
        self.timeout = timeout

    # ------------------------------------------------------------ plumbing
    def _guard_write(self, action: str) -> None:
        s = self.settings
        if s.is_production and not s.allow_production_writes:
            raise ProductionBlocked(
                f"{action} is disabled in production. Set TBK_ALLOW_PRODUCTION_WRITES=yes "
                "if you really want an assistant to move real money."
            )

    def _request(self, method: str, path: str, body: dict | None = None, *, mall: bool = False) -> Any:
        s = self.settings
        code = s.mall_commerce_code if mall else s.commerce_code
        if mall and not code:
            raise ValidationError("TBK_MALL_COMMERCE_CODE is not set")
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(
            s.base_url() + path,
            data=data,
            method=method,
            headers={
                "Tbk-Api-Key-Id": code,
                "Tbk-Api-Key-Secret": s.api_key_secret,
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "tbk-mcp",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                parsed = json.loads(raw)
            except ValueError:
                parsed = raw.decode("utf-8", "replace")
            message = parsed.get("error_message") if isinstance(parsed, dict) else str(parsed)
            raise TransbankError(e.code, message or e.reason, parsed) from None
        except urllib.error.URLError as e:
            raise TransbankError(None, f"could not reach {s.host}: {e.reason}") from None
        return json.loads(raw) if raw else {}

    # ---------------------------------------------------------- Webpay Plus
    def create(self, buy_order: str, session_id: str, amount: int, return_url: str) -> dict:
        self._guard_write("create")
        body = {
            "buy_order": _check_buy_order(buy_order),
            "session_id": self._session(session_id),
            "amount": _check_amount(amount),
            "return_url": self._return_url(return_url),
        }
        return self._request("POST", "/transactions", body)

    def commit(self, token: str) -> dict:
        self._guard_write("commit")
        return self._request("PUT", f"/transactions/{_check_token(token)}")

    def status(self, token: str) -> dict:
        return self._request("GET", f"/transactions/{_check_token(token)}")

    def refund(self, token: str, amount: int) -> dict:
        self._guard_write("refund")
        return self._request("POST", f"/transactions/{_check_token(token)}/refunds", {"amount": _check_amount(amount)})

    def capture(self, token: str, buy_order: str, authorization_code: str, capture_amount: int) -> dict:
        self._guard_write("capture")
        body = {
            "buy_order": _check_buy_order(buy_order),
            "authorization_code": self._auth_code(authorization_code),
            "capture_amount": _check_amount(capture_amount),
        }
        return self._request("PUT", f"/transactions/{_check_token(token)}/capture", body)

    # ------------------------------------------------------------- Mall
    def mall_create(self, buy_order: str, session_id: str, return_url: str, details: list[dict]) -> dict:
        self._guard_write("mall create")
        if not details:
            raise ValidationError("details needs at least one store")
        clean = []
        for i, item in enumerate(details):
            clean.append(
                {
                    "amount": _check_amount(item.get("amount")),
                    "commerce_code": _check_commerce_code(str(item.get("commerce_code", ""))),
                    "buy_order": _check_buy_order(str(item.get("buy_order", "")), f"details[{i}].buy_order"),
                }
            )
        body = {
            "buy_order": _check_buy_order(buy_order),
            "session_id": self._session(session_id),
            "return_url": self._return_url(return_url),
            "details": clean,
        }
        return self._request("POST", "/transactions", body, mall=True)

    def mall_commit(self, token: str) -> dict:
        self._guard_write("mall commit")
        return self._request("PUT", f"/transactions/{_check_token(token)}", mall=True)

    def mall_status(self, token: str) -> dict:
        return self._request("GET", f"/transactions/{_check_token(token)}", mall=True)

    def mall_refund(self, token: str, commerce_code: str, buy_order: str, amount: int) -> dict:
        self._guard_write("mall refund")
        body = {
            "commerce_code": _check_commerce_code(commerce_code),
            "buy_order": _check_buy_order(buy_order),
            "amount": _check_amount(amount),
        }
        return self._request("POST", f"/transactions/{_check_token(token)}/refunds", body, mall=True)

    # ----------------------------------------------------------- checks
    @staticmethod
    def _session(session_id: str) -> str:
        if not session_id or len(session_id) > 61:
            raise ValidationError("session_id must be 1-61 characters")
        return session_id

    def _return_url(self, url: str) -> str:
        if not url or len(url) > 256:
            raise ValidationError("return_url must be 1-256 characters")
        if not re.match(r"^https?://", url):
            raise ValidationError("return_url must start with http:// or https://")
        if self.settings.is_production and url.startswith("http://"):
            raise ValidationError("use an https:// return_url in production")
        return url

    @staticmethod
    def _auth_code(code: str) -> str:
        if not code or len(code) > 6:
            raise ValidationError("authorization_code must be 1-6 characters")
        return code
