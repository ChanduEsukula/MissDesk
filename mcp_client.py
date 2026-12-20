"""Genuine Model Context Protocol (MCP) client connecting MissDesk to ust_mcp_server.py.

Communicates over real MCP stdio JSON-RPC using the official `mcp` Python SDK.
Safe to invoke from both sync LangGraph nodes and FastAPI endpoints.
"""
import asyncio
import concurrent.futures
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER_SCRIPT = Path(__file__).resolve().parent / "ust_mcp_server.py"


async def _async_list_tools() -> List[Dict[str, Any]]:
    params = StdioServerParameters(command=sys.executable, args=[str(SERVER_SCRIPT)])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            resp = await session.list_tools()
            return [
                {
                    "name": t.name,
                    "description": t.description or "",
                    "input_schema": getattr(t, "inputSchema", {}) or {},
                }
                for t in resp.tools
            ]


async def _async_call_tool(tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    params = StdioServerParameters(command=sys.executable, args=[str(SERVER_SCRIPT)])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(tool_name, arguments=arguments)
            texts = []
            for item in getattr(result, "content", []) or []:
                txt = getattr(item, "text", None)
                if txt:
                    texts.append(txt)
            raw = "\n".join(texts).strip()
            if not raw:
                return {"status": "empty", "tool": tool_name}
            try:
                parsed = json.loads(raw)
                return parsed if isinstance(parsed, dict) else {"result": parsed}
            except json.JSONDecodeError:
                return {"raw_text": raw}


def _run_coro_sync(coro, timeout: float = 18.0):
    """Run an async coroutine safely whether or not an event loop is already running."""
    try:
        asyncio.get_running_loop()
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            fut = pool.submit(asyncio.run, asyncio.wait_for(coro, timeout=timeout))
            return fut.result(timeout=timeout + 2.0)
    except RuntimeError:
        return asyncio.run(asyncio.wait_for(coro, timeout=timeout))


def list_mcp_tools(timeout: float = 12.0) -> List[Dict[str, Any]]:
    try:
        return _run_coro_sync(_async_list_tools(), timeout=timeout)
    except Exception:
        return []


def call_mcp_tool(tool_name: str, arguments: Dict[str, Any], timeout: float = 18.0) -> Dict[str, Any]:
    """Invoke a read-only tool on ust_mcp_server.py over genuine MCP JSON-RPC."""
    t0 = time.monotonic()
    try:
        payload = _run_coro_sync(_async_call_tool(tool_name, arguments), timeout=timeout)
        payload["_mcp_meta"] = {
            "protocol": "mcp_stdio_jsonrpc",
            "server": "missdesk-ust-university-mcp",
            "tool": tool_name,
            "latency_ms": round((time.monotonic() - t0) * 1000.0, 1),
            "ok": True,
        }
        return payload
    except Exception as exc:
        return {
            "status": "unavailable",
            "verified": False,
            "reason": f"MCP tool '{tool_name}' failed: {type(exc).__name__}: {exc}",
            "_mcp_meta": {
                "protocol": "mcp_stdio_jsonrpc",
                "server": "missdesk-ust-university-mcp",
                "tool": tool_name,
                "latency_ms": round((time.monotonic() - t0) * 1000.0, 1),
                "ok": False,
            },
        }
