import sys
from contextlib import AsyncExitStack
from pathlib import Path

from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools as _load_mcp_tools_for_session

MCP_SERVERS_DIR = Path(__file__).resolve().parent.parent / "mcp_servers"

SERVER_FILES = {
    "scheduling": "scheduling_server.py",
    "knowledge_base": "knowledge_base_server.py",
    "database": "database_server.py",
}


def _server_config(filename: str) -> dict:
    return {
        "command": sys.executable,
        "args": [str(MCP_SERVERS_DIR / filename)],
        "transport": "stdio",
    }


async def open_mcp_tools(stack: AsyncExitStack) -> list[BaseTool]:
    """Open one persistent stdio session per MCP server and return their tools.

    langchain-mcp-adapters' plain `client.get_tools()` opens a brand-new
    subprocess for *every single tool call*, which is both slow (the
    knowledge-base server re-imports chromadb and rebuilds its FAQ collection
    from scratch on each call) and unreliable under rapid repeated subprocess
    launches on Windows (observed anyio.BrokenResourceError after a handful of
    calls). Instead, each server's session is entered once into `stack` — the
    caller keeps `stack` open for the whole conversation and the sessions
    (and their subprocesses) close together when it exits.
    """
    client = MultiServerMCPClient(
        {name: _server_config(fname) for name, fname in SERVER_FILES.items()}
    )

    all_tools: list[BaseTool] = []
    for name in SERVER_FILES:
        session = await stack.enter_async_context(client.session(name))
        all_tools.extend(await _load_mcp_tools_for_session(session))
    return all_tools
