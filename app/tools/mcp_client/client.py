import asyncio
import json
import os
from pathlib import Path
from threading import Lock
from time import time
from typing import Any, Dict, List, Optional

from mcp import ClientSession
from mcp.client.sse import sse_client
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.client.streamable_http import streamablehttp_client
from app.core.logger import get_logger


# Small in-process cache to avoid listing tools every step.
_CACHE_TTL_SECONDS = 30
_cache_lock = Lock()
_tool_cache: Dict[str, Any] = {
    "tools": [],
    "updated_at": 0.0,
}

logger = get_logger("tools.mcp_client")


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _server_command() -> str:
    return os.getenv("MCP_SERVER_COMMAND", "python")


def _server_args() -> List[str]:
    raw = os.getenv("MCP_SERVER_ARGS")
    if raw:
        return [part for part in raw.split(" ") if part]
    return ["graph_rag/src/mcp/server_main.py"]


def _server_cwd() -> str:
    return os.getenv("MCP_SERVER_CWD", str(_repo_root()))


def _server_transport() -> str:
    return os.getenv("MCP_SERVER_TRANSPORT", "stdio").strip().lower()


def _server_url() -> str:
    return os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8766/mcp")


def _server_headers() -> Dict[str, str]:
    raw = os.getenv("MCP_SERVER_HEADERS_JSON", "").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return {str(k): str(v) for k, v in data.items()}
    except Exception as exc:
        logger.warning("[MCP-CLIENT] Invalid MCP_SERVER_HEADERS_JSON: %s", exc)
    return {}


def _build_server_params() -> StdioServerParameters:
    env = os.environ.copy()
    env.setdefault("MCP_TRANSPORT", "stdio")
    env.setdefault("MCP_SHOW_BANNER", "0")
    return StdioServerParameters(
        command=_server_command(),
        args=_server_args(),
        cwd=_server_cwd(),
        env=env,
    )


def _normalize_schema(schema: Any) -> Dict[str, Any]:
    if schema is None:
        return {}
    if hasattr(schema, "model_dump"):
        return schema.model_dump()
    if isinstance(schema, dict):
        return schema
    try:
        return json.loads(str(schema))
    except Exception:
        return {}


def _normalize_content_item(item: Any) -> Dict[str, Any]:
    # MCP SDK content items are often pydantic models.
    if hasattr(item, "model_dump"):
        return item.model_dump()

    data: Dict[str, Any] = {
        "type": getattr(item, "type", None),
    }
    if hasattr(item, "text"):
        data["text"] = getattr(item, "text")
    if hasattr(item, "data"):
        data["data"] = getattr(item, "data")
    return data


async def _list_tools_async() -> List[Dict[str, Any]]:
    transport = _server_transport()
    tools: List[Dict[str, Any]] = []

    async def _collect_tools(session: ClientSession) -> None:
        nonlocal tools
        await session.initialize()
        result = await session.list_tools()
        for tool in result.tools:
            tools.append(
                {
                    "name": getattr(tool, "name", ""),
                    "title": getattr(tool, "title", ""),
                    "description": getattr(tool, "description", "") or getattr(tool, "title", ""),
                    "input_schema": _normalize_schema(getattr(tool, "inputSchema", None)),
                }
            )

    if transport in {"http", "streamable-http", "streamable_http"}:
        url = _server_url()
        headers = _server_headers() or None
        logger.info("[MCP-CLIENT] Discovering tools | transport=streamable-http url=%s", url)
        async with streamablehttp_client(url, headers=headers) as (read_stream, write_stream, _):
            async with ClientSession(read_stream, write_stream) as session:
                await _collect_tools(session)
    elif transport == "sse":
        url = _server_url()
        headers = _server_headers() or None
        logger.info("[MCP-CLIENT] Discovering tools | transport=sse url=%s", url)
        async with sse_client(url, headers=headers) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await _collect_tools(session)
    else:
        params = _build_server_params()
        logger.info(
            "[MCP-CLIENT] Discovering tools | transport=stdio command=%s args=%s cwd=%s",
            params.command,
            params.args,
            params.cwd,
        )
        async with stdio_client(params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await _collect_tools(session)

    logger.info(
        "[MCP-CLIENT] Discovery success | count=%s names=%s",
        len(tools),
        [item.get("name") for item in tools],
    )
    return tools


async def _call_tool_async(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    transport = _server_transport()
    logger.info("[MCP-CLIENT] Calling tool=%s args=%s transport=%s", name, arguments, transport)

    async def _invoke(session: ClientSession) -> Dict[str, Any]:
        await session.initialize()
        result = await session.call_tool(name=name, arguments=arguments)
        content = [_normalize_content_item(item) for item in result.content]
        logger.info(
            "[MCP-CLIENT] Tool result | tool=%s is_error=%s content_items=%s",
            name,
            bool(getattr(result, "isError", False)),
            len(content),
        )
        return {
            "is_error": bool(getattr(result, "isError", False)),
            "content": content,
        }

    if transport in {"http", "streamable-http", "streamable_http"}:
        url = _server_url()
        headers = _server_headers() or None
        async with streamablehttp_client(url, headers=headers) as (read_stream, write_stream, _):
            async with ClientSession(read_stream, write_stream) as session:
                return await _invoke(session)

    if transport == "sse":
        url = _server_url()
        headers = _server_headers() or None
        async with sse_client(url, headers=headers) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                return await _invoke(session)

    params = _build_server_params()
    async with stdio_client(params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            return await _invoke(session)


def list_tools(force_refresh: bool = False) -> List[Dict[str, Any]]:
    now = time()
    with _cache_lock:
        is_fresh = now - _tool_cache["updated_at"] <= _CACHE_TTL_SECONDS
        if not force_refresh and is_fresh and _tool_cache["tools"]:
            logger.info(
                "[MCP-CLIENT] Using cached tools | count=%s",
                len(_tool_cache["tools"]),
            )
            return list(_tool_cache["tools"])

    tools = asyncio.run(_list_tools_async())
    with _cache_lock:
        _tool_cache["tools"] = tools
        _tool_cache["updated_at"] = now
    logger.info("[MCP-CLIENT] Cache updated | count=%s", len(tools))
    return list(tools)


def tool_names(force_refresh: bool = False) -> List[str]:
    return [item.get("name", "") for item in list_tools(force_refresh=force_refresh) if item.get("name")]


def call_tool(name: str, arguments: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    args = arguments or {}
    return asyncio.run(_call_tool_async(name=name, arguments=args))
