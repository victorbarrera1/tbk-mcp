"""MCP server exposing Webpay Plus to coding assistants."""

from __future__ import annotations

import functools
import html
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from . import __version__, config, doctor, knowledge
from .client import TransbankError, ValidationError, WebpayClient

INSTRUCTIONS = """\
Unofficial tools for Transbank's Webpay Plus REST API (Chile). By default everything runs
against Transbank's integration environment with its public test credentials, so no real
money moves. Use tbk_test_cards for cards that approve or reject. After webpay_create the
buyer (or the developer) must open the returned url and pay; only then does webpay_commit
succeed. In production, create, commit, refund and capture stay disabled unless the user
set TBK_ALLOW_PRODUCTION_WRITES=yes. Read the tbk://flow resource before writing
integration code.
"""

READ = ToolAnnotations(read_only_hint=True, open_world_hint=True)
WRITE = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=True)
MONEY_BACK = ToolAnnotations(read_only_hint=False, destructive_hint=True, open_world_hint=True)
LOCAL = ToolAnnotations(read_only_hint=True, open_world_hint=False)


EXPECTED = (TransbankError, ValidationError, config.ConfigError, config.ProductionBlocked)


def friendly(fn: Callable) -> Callable:
    """Show the assistant why a call failed instead of a bare 'Error executing tool'."""

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except EXPECTED as e:
            raise ToolError(str(e)) from e

    return wrapper


def _client() -> WebpayClient:
    return WebpayClient(config.load())


def payment_form(url: str, token: str) -> str:
    """HTML that sends the buyer to Webpay, as Transbank expects (POST with token_ws)."""
    return (
        f'<form method="post" action="{html.escape(url, quote=True)}">\n'
        f'  <input type="hidden" name="token_ws" value="{html.escape(token, quote=True)}">\n'
        '  <button type="submit">Pagar con Webpay</button>\n'
        "</form>"
    )


def build_server() -> MCPServer:
    mcp = MCPServer("tbk-mcp", version=__version__, instructions=INSTRUCTIONS)

    @mcp.tool(annotations=LOCAL)
    @friendly
    def tbk_config() -> dict:
        """Show which environment, host and commerce code are in use (never the secret)."""
        return config.load().describe()

    @mcp.tool(annotations=WRITE)
    @friendly
    def webpay_create(
        amount: int,
        return_url: str = "http://localhost:8000/webpay/return",
        buy_order: str = "",
        session_id: str = "",
    ) -> dict:
        """Create a Webpay Plus transaction and get the URL where the buyer pays.

        amount is in whole Chilean pesos. buy_order (max 26 chars) and session_id (max 61)
        are generated when empty. The buyer must open `pay_url` (or submit `payment_form`)
        before webpay_commit can succeed.
        """
        stamp = time.strftime("%Y%m%d%H%M%S")
        buy_order = buy_order or f"mcp-{stamp}"
        session_id = session_id or f"session-{stamp}"
        settings = config.load()
        res = WebpayClient(settings).create(buy_order, session_id, amount, return_url)
        out: dict[str, Any] = {
            "token": res["token"],
            "url": res["url"],
            "pay_url": f"{res['url']}?token_ws={res['token']}",
            "payment_form": payment_form(res["url"], res["token"]),
            "buy_order": buy_order,
            "session_id": session_id,
            "next": "Open pay_url, pay, then call webpay_commit with the token within 5 minutes of creating it.",
        }
        if not settings.is_production:
            out["test_card"] = knowledge.TEST_CARDS[0] | {"login": knowledge.TEST_LOGIN}
        return out

    @mcp.tool(annotations=WRITE)
    @friendly
    def webpay_commit(token: str) -> dict:
        """Confirm a transaction after the buyer returns. Required for the payment to count."""
        res = _client().commit(token)
        return {"response": res, "explanation": knowledge.explain(res)}

    @mcp.tool(annotations=READ)
    @friendly
    def webpay_status(token: str) -> dict:
        """Look up a transaction (up to 7 days old) and say whether it is paid."""
        res = _client().status(token)
        return {"response": res, "explanation": knowledge.explain(res)}

    @mcp.tool(annotations=MONEY_BACK)
    @friendly
    def webpay_refund(token: str, amount: int) -> dict:
        """Refund all or part of an authorized transaction.

        Transbank decides whether it is a reversal (no trace for the buyer) or a nullification.
        """
        return _client().refund(token, amount)

    @mcp.tool(annotations=WRITE)
    @friendly
    def webpay_capture(token: str, buy_order: str, authorization_code: str, capture_amount: int) -> dict:
        """Capture a deferred-capture transaction (needs a commerce code set up for it)."""
        return _client().capture(token, buy_order, authorization_code, capture_amount)

    @mcp.tool(annotations=WRITE)
    @friendly
    def webpay_mall_create(
        details: list[dict],
        return_url: str = "http://localhost:8000/webpay/return",
        buy_order: str = "",
        session_id: str = "",
    ) -> dict:
        """Create a Webpay Plus Mall transaction that pays several stores at once.

        details: [{"amount": 1000, "commerce_code": "597055555536", "buy_order": "store1-1"}, ...].
        In integration the stores are 597055555536 and 597055555537.
        """
        stamp = time.strftime("%Y%m%d%H%M%S")
        buy_order = buy_order or f"mall-{stamp}"
        session_id = session_id or f"session-{stamp}"
        res = _client().mall_create(buy_order, session_id, return_url, details)
        return {
            "token": res["token"],
            "url": res["url"],
            "pay_url": f"{res['url']}?token_ws={res['token']}",
            "payment_form": payment_form(res["url"], res["token"]),
            "buy_order": buy_order,
            "session_id": session_id,
        }

    @mcp.tool(annotations=WRITE)
    @friendly
    def webpay_mall_commit(token: str) -> dict:
        """Confirm a Mall transaction after the buyer returns."""
        res = _client().mall_commit(token)
        details = [d | {"explanation": knowledge.explain(d)} for d in res.get("details", [])]
        return {"response": res | {"details": details}}

    @mcp.tool(annotations=READ)
    @friendly
    def webpay_mall_status(token: str) -> dict:
        """Look up a Mall transaction and each store's result."""
        res = _client().mall_status(token)
        details = [d | {"explanation": knowledge.explain(d)} for d in res.get("details", [])]
        return {"response": res | {"details": details}}

    @mcp.tool(annotations=MONEY_BACK)
    @friendly
    def webpay_mall_refund(token: str, commerce_code: str, buy_order: str, amount: int) -> dict:
        """Refund one store of a Mall transaction, using that store's commerce code and buy order."""
        return _client().mall_refund(token, commerce_code, buy_order, amount)

    @mcp.tool(annotations=LOCAL)
    @friendly
    def tbk_test_cards() -> dict:
        """Cards, RUT and password that work in Transbank's integration environment."""
        return {"cards": knowledge.TEST_CARDS, "login": knowledge.TEST_LOGIN}

    @mcp.tool(annotations=LOCAL)
    @friendly
    def tbk_return_url_cases() -> dict:
        """What the return_url receives when a payment succeeds, is cancelled or times out."""
        return {"cases": knowledge.RETURN_URL_CASES, "timings": knowledge.TIMINGS}

    @mcp.tool(annotations=LOCAL)
    @friendly
    def tbk_doctor(path: str = ".") -> dict:
        """Check a project folder for common Webpay integration mistakes."""
        root = Path(path).expanduser()
        if not root.exists():
            return {"error": f"{path} does not exist"}
        issues = doctor.check([root])
        return {
            "issues": [i.to_dict() for i in issues],
            "rules": doctor.RULES,
            "summary": f"{len(issues)} issue(s)" if issues else "no issues found",
        }

    @mcp.resource("tbk://flow", mime_type="text/plain")
    def flow() -> str:
        """The Webpay Plus payment flow, step by step."""
        return knowledge.FLOW

    @mcp.resource("tbk://test-cards", mime_type="application/json")
    def cards() -> dict:
        """Integration test cards and login."""
        return {"cards": knowledge.TEST_CARDS, "login": knowledge.TEST_LOGIN}

    return mcp


def main() -> None:
    build_server().run("stdio")
