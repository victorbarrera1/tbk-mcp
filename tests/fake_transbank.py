"""A small stand-in for Transbank's integration API, for tests.

It checks headers and field limits the way the real API documents them and keeps
transactions in memory. A test "pays" a transaction by calling ``pay(token, approved)``.
"""

from __future__ import annotations

import json
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tbk_mcp.config import INTEGRATION_API_KEY_SECRET, INTEGRATION_CODES

PREFIX = "/rswebpaytransaction/api/webpay/v1.2/transactions"


class FakeTransbank:
    def __init__(self) -> None:
        self.tx: dict[str, dict] = {}
        self.requests: list[tuple[str, str, dict]] = []
        handler = self._handler()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.host = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.server.shutdown()

    def pay(self, token: str, approved: bool = True) -> None:
        t = self.tx[token]
        t["paid"] = approved

    def _handler(self):
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code: int, body: dict) -> None:
                data = json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _body(self) -> dict:
                n = int(self.headers.get("Content-Length") or 0)
                return json.loads(self.rfile.read(n)) if n else {}

            def _auth(self) -> bool:
                ok = (
                    self.headers.get("Tbk-Api-Key-Secret") == INTEGRATION_API_KEY_SECRET
                    and self.headers.get("Tbk-Api-Key-Id") in INTEGRATION_CODES.values()
                )
                if not ok:
                    self._send(401, {"error_message": "Not Authorized"})
                return ok

            def _route(self, method: str) -> None:
                body = self._body() if method in ("POST", "PUT") else {}
                fake.requests.append((method, self.path, body))
                if not self.path.startswith(PREFIX) or not self._auth():
                    if self.path.startswith(PREFIX):
                        return
                    return self._send(404, {"error_message": "not found"})
                rest = self.path[len(PREFIX) :].strip("/").split("/")
                code = self.headers["Tbk-Api-Key-Id"]
                if method == "POST" and rest == [""]:
                    if len(body.get("buy_order", "")) > 26:
                        return self._send(422, {"error_message": "buy_order is too long"})
                    token = secrets.token_hex(32)
                    fake.tx[token] = {"body": body, "code": code, "paid": None, "committed": False}
                    return self._send(200, {"token": token, "url": f"{fake.host}/webpayserver/initTransaction"})
                token = rest[0]
                t = fake.tx.get(token)
                if t is None:
                    return self._send(422, {"error_message": "Invalid value for parameter: token"})
                b = t["body"]
                base = {"buy_order": b["buy_order"], "session_id": b["session_id"],
                        "card_detail": {"card_number": "6623"}, "accounting_date": "1221",
                        "transaction_date": "2026-12-21T21:00:00.000Z", "vci": "TSY"}  # fmt: skip
                if method == "PUT" and len(rest) == 1:
                    if t["paid"] is None:
                        return self._send(
                            422, {"error_message": "Invalid status '0' for transaction while authorizing"}
                        )
                    t["committed"] = True
                if method in ("PUT", "GET") and len(rest) == 1:
                    if "details" in b:
                        details = [
                            {"amount": d["amount"], "commerce_code": d["commerce_code"], "buy_order": d["buy_order"],
                             "status": "AUTHORIZED" if t["paid"] else "FAILED", "response_code": 0 if t["paid"] else -1,
                             "authorization_code": "1213", "payment_type_code": "VN", "installments_number": 0}
                            for d in b["details"]
                        ]  # fmt: skip
                        return self._send(200, base | {"details": details})
                    if t["paid"] is None:
                        return self._send(200, base | {"amount": b["amount"], "status": "INITIALIZED"})
                    return self._send(200, base | {
                        "amount": b["amount"], "status": t.get("status", "AUTHORIZED" if t["paid"] else "FAILED"),
                        "authorization_code": "1213", "payment_type_code": "VD", "response_code": 0 if t["paid"] else -1,
                        "installments_number": 0, "balance": t.get("balance", b["amount"])})  # fmt: skip
                if method == "POST" and rest[1:] == ["refunds"]:
                    if not t["committed"]:
                        return self._send(422, {"error_message": "Transaction not authorized"})
                    t["status"] = "NULLIFIED"
                    t["balance"] = 0
                    return self._send(200, {"type": "NULLIFIED", "authorization_code": "123456", "balance": 0,
                                            "nullified_amount": body["amount"], "response_code": 0})  # fmt: skip
                if method == "PUT" and rest[1:] == ["capture"]:
                    return self._send(200, {"token": token, "authorization_code": body["authorization_code"],
                                            "captured_amount": body["capture_amount"], "response_code": 0})  # fmt: skip
                return self._send(404, {"error_message": "unknown route"})

            def do_GET(self):  # noqa: N802
                self._route("GET")

            def do_POST(self):  # noqa: N802
                self._route("POST")

            def do_PUT(self):  # noqa: N802
                self._route("PUT")

        return H
