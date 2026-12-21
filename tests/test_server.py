import json

import pytest
from mcp import Client

from tbk_mcp.server import build_server


def data(result):
    if result.structured_content is not None:
        return result.structured_content.get("result", result.structured_content)
    return json.loads(result.content[0].text)


@pytest.mark.anyio
async def test_lists_tools_and_resources():
    async with Client(build_server()) as c:
        names = {t.name for t in (await c.list_tools()).tools}
        assert {"webpay_create", "webpay_commit", "webpay_status", "webpay_refund", "tbk_doctor",
                "tbk_test_cards", "webpay_mall_create"} <= names  # fmt: skip
        tools = {t.name: t for t in (await c.list_tools()).tools}
        assert tools["webpay_status"].annotations.read_only_hint is True
        assert tools["webpay_refund"].annotations.destructive_hint is True
        uris = {str(r.uri) for r in (await c.list_resources()).resources}
        assert "tbk://flow" in uris


@pytest.mark.anyio
async def test_payment_through_mcp(tbk):
    async with Client(build_server()) as c:
        created = data(await c.call_tool("webpay_create", {"amount": 9990}))
        assert created["buy_order"].startswith("mcp-")
        assert 'name="token_ws"' in created["payment_form"]
        assert created["test_card"]["number"] == "4051 8856 0044 6623"
        tbk.pay(created["token"])
        committed = data(await c.call_tool("webpay_commit", {"token": created["token"]}))
        assert committed["explanation"]["paid"] is True
        assert committed["explanation"]["payment_type"].startswith("Venta Débito")


@pytest.mark.anyio
async def test_rejected_payment_is_explained(tbk):
    async with Client(build_server()) as c:
        created = data(await c.call_tool("webpay_create", {"amount": 1000}))
        tbk.pay(created["token"], approved=False)
        committed = data(await c.call_tool("webpay_commit", {"token": created["token"]}))
        assert committed["explanation"]["paid"] is False
        assert "Rejected" in committed["explanation"]["response_code_meaning"]


@pytest.mark.anyio
async def test_errors_come_back_as_tool_errors(tbk):
    async with Client(build_server()) as c:
        result = await c.call_tool("webpay_create", {"amount": 1000, "buy_order": "x" * 27})
        assert result.is_error
        assert "1-26 characters" in result.content[0].text


@pytest.mark.anyio
async def test_doctor_tool(tmp_path):
    (tmp_path / "r.py").write_text('token = request.args["token_ws"]', "utf-8")
    async with Client(build_server()) as c:
        out = data(await c.call_tool("tbk_doctor", {"path": str(tmp_path)}))
        assert out["issues"][0]["rule"] == "TBK002"
