import os
import sys

import pytest
from mcp import Client, StdioServerParameters


@pytest.mark.anyio
async def test_server_starts_over_stdio():
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [os.path.join(os.path.dirname(__file__), "..", "src"), env.get("PYTHONPATH", "")]
    )
    params = StdioServerParameters(command=sys.executable, args=["-m", "tbk_mcp"], env=env)
    async with Client(params) as c:
        names = {t.name for t in (await c.list_tools()).tools}
    assert "webpay_create" in names
