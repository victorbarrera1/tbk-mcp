"""Start tbk-mcp over stdio, like an assistant would, and list what it offers."""

import asyncio
import sys

from mcp import Client, StdioServerParameters


async def main() -> None:
    params = StdioServerParameters(command=sys.executable, args=["-m", "tbk_mcp"])
    async with Client(params) as c:
        for tool in (await c.list_tools()).tools:
            print(f"{tool.name:22} {tool.description.splitlines()[0]}")


asyncio.run(main())
