"""Launch the server as a subprocess over stdio, the way Claude Desktop does."""
import asyncio
import sys
from pathlib import Path

from fastmcp import Client

SERVER = str(Path(__file__).resolve().parent.parent / "src" / "server.py")


async def main():
    async with Client(SERVER) as client:      # a .py path means stdio transport
        tools = await client.list_tools()
        print("Tools:", sorted(t.name for t in tools))
        result = await client.call_tool("get_current_date", {})
        print("Result:", result.data if hasattr(result, "data") else result)


if __name__ == "__main__":
    asyncio.run(main())