import asyncio
import json
import os
import re
from contextlib import asynccontextmanager

from fastapi import HTTPException
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.types import TextContent


MCP_TOOL_NAME = r"mcp_[A-Za-z0-9_-]{1,60}"


@asynccontextmanager
async def connect(url: str):
    try:
        async with asyncio.timeout(15):
            async with streamable_http_client(url) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    yield session
    except Exception as error:
        raise HTTPException(502, "The MCP server request failed. Check its configuration and try again.") from error


async def list_tools() -> dict[str, dict]:
    url = os.environ.get("INTELLIFLOW_MCP_URL")
    allowed = {name.strip() for name in os.environ.get("INTELLIFLOW_MCP_TOOLS", "").split(",") if name.strip()}
    if not url or not allowed:
        return {}

    tools = {}
    async with connect(url) as session:
        cursor = None
        while True:
            page = await session.list_tools(cursor=cursor)
            for tool in page.tools:
                name = f"mcp_{tool.name}"
                if (tool.name in allowed and re.fullmatch(MCP_TOOL_NAME, name)
                        and tool.annotations and tool.annotations.readOnlyHint is True):
                    tools[name] = {
                        "name": name, "description": tool.description or tool.name,
                        "parameters": tool.inputSchema,
                    }
            cursor = page.nextCursor
            if not cursor or len(tools) == len(allowed):
                return tools


async def call_tool(name: str, arguments: dict) -> str:
    url = os.environ["INTELLIFLOW_MCP_URL"]
    async with connect(url) as session:
        result = await session.call_tool(name.removeprefix("mcp_"), arguments)
    if result.isError:
        raise HTTPException(502, f"MCP tool {name} returned an error.")
    if result.structuredContent is not None:
        output = json.dumps(result.structuredContent, ensure_ascii=False)
    else:
        output = "\n".join(item.text for item in result.content if isinstance(item, TextContent))
    if not output or len(output) > 10_000:
        raise HTTPException(502, f"MCP tool {name} must return text or JSON up to 10,000 characters.")
    return output
