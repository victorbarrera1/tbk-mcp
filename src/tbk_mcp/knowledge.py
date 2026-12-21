"""Facts about Webpay Plus an assistant needs while building or debugging an integration.

Sources: transbankdevelopers.cl (Webpay REST API reference, Webpay Plus
documentation and "Cómo empezar"), read on 21 December 2026.
"""

from __future__ import annotations

TEST_CARDS = [
    {"brand": "VISA (credit)", "number": "4051 8856 0044 6623", "cvv": "123", "result": "approved"},
    {"brand": "AMEX (credit)", "number": "3700 0000 0002 032", "cvv": "1234", "result": "approved"},
    {"brand": "MASTERCARD (credit)", "number": "5186 0595 5959 0568", "cvv": "123", "result": "rejected"},
    {"brand": "Redcompra (debit)", "number": "4051 8842 3993 7763", "cvv": None, "result": "approved"},
    {"brand": "Redcompra (debit)", "number": "4511 3466 6003 7060", "cvv": None, "result": "approved"},
    {"brand": "Redcompra (debit)", "number": "5186 0085 4123 3829", "cvv": None, "result": "rejected"},
    {"brand": "VISA (prepaid)", "number": "4051 8860 0005 6590", "cvv": "123", "result": "approved"},
    {"brand": "MASTERCARD (prepaid)", "number": "5186 1741 1062 9480", "cvv": "123", "result": "rejected"},
]
TEST_LOGIN = {
    "rut": "11.111.111-1",
    "password": "123",
    "note": "Bank authentication screen in integration. Any future expiry date works.",
}

PAYMENT_TYPE_CODES = {
    "VD": "Venta Débito (debit card)",
    "VN": "Venta Normal (credit, one payment)",
    "VC": "Venta en cuotas (credit, installments)",
    "SI": "3 cuotas sin interés",
    "S2": "2 cuotas sin interés",
    "NC": "N cuotas sin interés",
    "VP": "Venta Prepago (prepaid card)",
}

STATUSES = {
    "INITIALIZED": "Created; the buyer hasn't finished paying, or the payment was never committed.",
    "AUTHORIZED": "Approved and committed. Deliver the order.",
    "REVERSED": "Undone completely by a reversal (no charge appears for the buyer).",
    "FAILED": "Rejected or failed. Don't deliver.",
    "NULLIFIED": "Fully refunded by a nullification.",
    "PARTIALLY_NULLIFIED": "Partly refunded; `balance` is what remains charged.",
    "CAPTURED": "Deferred-capture transaction that has been captured.",
}

RETURN_URL_CASES = [
    {
        "case": "Normal flow (approved or rejected)",
        "receives": ["token_ws"],
        "do": "Call commit with token_ws, then check response_code == 0 and status == AUTHORIZED.",
    },
    {
        "case": "Buyer cancels on the payment form",
        "receives": ["TBK_TOKEN", "TBK_ORDEN_COMPRA", "TBK_ID_SESION"],
        "do": "Don't commit. Show 'payment cancelled' and keep the order unpaid.",
    },
    {
        "case": "Payment form times out",
        "receives": ["TBK_ORDEN_COMPRA", "TBK_ID_SESION"],
        "do": "No token arrives. Mark the order unpaid and let the buyer try again.",
    },
    {
        "case": "Error on the form, buyer clicks 'volver al sitio'",
        "receives": ["token_ws", "TBK_TOKEN", "TBK_ORDEN_COMPRA", "TBK_ID_SESION"],
        "do": "Both tokens present means the payment did not finish. Don't commit; treat as cancelled.",
    },
]

TIMINGS = {
    "token_lifetime": "A token can be used to pay for 5 minutes after create.",
    "form_timeout": "The payment form expires after 4 minutes in production, 10 in integration.",
    "status_window": "Status can be queried for 7 days after the transaction.",
    "return_method": (
        "Since API v1.1 the return is a GET, except that an aborted payment in integration "
        "arrives as POST. Accept both on the return_url."
    ),
}

FLOW = """\
Webpay Plus flow
1. Your backend calls create(buy_order, session_id, amount, return_url) and gets token + url.
2. Send the buyer to url with token_ws=<token>, as a POST form (or GET with the token in the query).
3. The buyer pays on Transbank's page and comes back to return_url.
4. Look at what return_url received (see the return_url cases):
   - only token_ws: call commit(token). Paid only if response_code == 0 and status == AUTHORIZED.
   - TBK_TOKEN present: the buyer cancelled or the form failed. Don't commit.
   - neither: the form timed out.
5. Commit right away. If anything is unclear later (a crash, a lost response), call status(token).
6. Refund with refund(token, amount). Transbank decides whether it is a reversal or a nullification.

Never validate the `vci` field: Transbank adds new values without notice. Use response_code.
CLP amounts are whole numbers. buy_order is at most 26 characters and must be unique.
"""


def explain(response: dict) -> dict:
    """Turn a commit or status response into a plain verdict."""
    code = response.get("response_code")
    status = response.get("status")
    paid = code == 0 and status in ("AUTHORIZED", "CAPTURED")
    if paid:
        verdict = "paid"
    elif status == "INITIALIZED":
        verdict = "not finished: the buyer hasn't completed the payment or it wasn't committed"
    elif status in ("NULLIFIED", "REVERSED"):
        verdict = "refunded"
    elif status == "PARTIALLY_NULLIFIED":
        verdict = "partly refunded"
    else:
        verdict = "not paid"
    out = {"verdict": verdict, "paid": paid}
    if status in STATUSES:
        out["status_meaning"] = STATUSES[status]
    if code not in (None, 0):
        out["response_code_meaning"] = (
            "Rejected. Any value other than 0 means the issuer or Transbank declined it. "
            "Ask the buyer to try another card; don't retry the same token."
        )
    ptc = response.get("payment_type_code")
    if ptc in PAYMENT_TYPE_CODES:
        out["payment_type"] = PAYMENT_TYPE_CODES[ptc]
    if response.get("installments_number"):
        out["installments"] = response["installments_number"]
    card = (response.get("card_detail") or {}).get("card_number")
    if card:
        out["card_last_digits"] = card
    return out
