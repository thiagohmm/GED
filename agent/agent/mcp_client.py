"""Cliente MCP (Model Context Protocol) e REST mirror para consultas jurídicas no agente.

Configurado por padrão para o **Legal MCP da MCP.AI** (`https://api.mcp.ai/api/legal`),
usando a API REST (descoberta automática dos 29 endpoints via `/_openapi`), e também
suportando servidores MCP padrão via Streamable HTTP (`http`) ou `stdio`.

Variáveis de ambiente:
- MCP_ENABLED=true|false
- MCP_LEGAL_TRANSPORT=rest|http|stdio  (padrão: rest)
- MCP_LEGAL_URL=https://api.mcp.ai/api/legal
- MCP_LEGAL_TOKEN=<Bearer token sk_live_... ou OAuth>
- MCP_LEGAL_COMMAND=<comando para modo stdio, ex.: npx ou python>
- MCP_LEGAL_ARGS=<argumentos separados por espaço para modo stdio>
- MCP_TIMEOUT_SECONDS=30
- MCP_TOOL_RESULT_MAX_CHARS=12000
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import shlex
import time
from contextlib import asynccontextmanager
from typing import Any
from urllib.parse import urljoin, urlparse

import requests

logger = logging.getLogger(__name__)

DEFAULT_MCP_URL = "https://api.mcp.ai/api/legal"
DEFAULT_TRANSPORT = "rest"
DEFAULT_TIMEOUT_SECONDS = 30
DEFAULT_MAX_RESULT_CHARS = 12000
TOOLS_CACHE_TTL_SECONDS = 300


def is_mcp_enabled() -> bool:
    return os.environ.get("MCP_ENABLED", "true").strip().lower() not in ("0", "false", "no", "off")


def _mcp_transport() -> str:
    return os.environ.get("MCP_LEGAL_TRANSPORT", DEFAULT_TRANSPORT).strip().lower()


def _mcp_url() -> str:
    return os.environ.get("MCP_LEGAL_URL", DEFAULT_MCP_URL).strip()


def _mcp_token() -> str:
    return os.environ.get("MCP_LEGAL_TOKEN", "").strip()


def _mcp_timeout() -> float:
    try:
        return float(os.environ.get("MCP_TIMEOUT_SECONDS", str(DEFAULT_TIMEOUT_SECONDS)))
    except ValueError:
        return float(DEFAULT_TIMEOUT_SECONDS)


def _max_result_chars() -> int:
    try:
        return int(os.environ.get("MCP_TOOL_RESULT_MAX_CHARS", str(DEFAULT_MAX_RESULT_CHARS)))
    except ValueError:
        return DEFAULT_MAX_RESULT_CHARS


def _truncate(text: str) -> str:
    limit = _max_result_chars()
    if len(text) > limit:
        return text[:limit] + "\n...[resultado truncado]"
    return text


class LegalMcpClient:
    """Cliente jurídico unificado (REST mirror mcp.ai / Streamable HTTP / STDIO) com cache e fallback."""

    def __init__(self) -> None:
        self._cached_tools: list[dict[str, Any]] | None = None
        self._rest_tool_urls: dict[str, str] = {}
        self._cache_expires_at: float = 0.0
        self._last_error: str | None = None

    # ------------------------------------------------------------------
    # Transporte REST (https://api.mcp.ai/api/legal — OpenAPI discovery)
    # ------------------------------------------------------------------
    def _rest_headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        token = _mcp_token()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def _rest_list_tools(self) -> list[dict[str, Any]]:
        base_url = _mcp_url().rstrip("/")
        if not base_url:
            raise RuntimeError("MCP_LEGAL_URL não definida para transporte rest.")
        openapi_url = f"{base_url}/_openapi"
        resp = requests.get(openapi_url, headers=self._rest_headers(), timeout=_mcp_timeout())
        if resp.status_code != 200:
            raise RuntimeError(f"GET {openapi_url} retornou HTTP {resp.status_code}: {resp.text[:300]}")
        spec = resp.json()

        parsed = urlparse(base_url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        servers = spec.get("servers") or []
        if servers and isinstance(servers[0], dict) and servers[0].get("url"):
            origin = str(servers[0]["url"]).rstrip("/")

        tools: list[dict[str, Any]] = []
        tool_urls: dict[str, str] = {}
        for path, methods in (spec.get("paths") or {}).items():
            if not isinstance(methods, dict):
                continue
            post_op = methods.get("post")
            if not isinstance(post_op, dict):
                continue
            op_id = post_op.get("operationId")
            if not op_id:
                continue
            req_body = post_op.get("requestBody") or {}
            schema = (
                ((req_body.get("content") or {}).get("application/json") or {}).get("schema")
                or {"type": "object", "properties": {}}
            )
            tools.append(
                {
                    "name": op_id,
                    "description": (post_op.get("summary") or post_op.get("description") or "").strip(),
                    "input_schema": schema,
                }
            )
            tool_urls[op_id] = urljoin(origin + "/", str(path).lstrip("/"))

        self._rest_tool_urls = tool_urls
        return tools

    def _rest_call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> str:
        url = self._rest_tool_urls.get(name)
        if not url:
            self.list_tools_sync(force_refresh=True)
            url = self._rest_tool_urls.get(name)
        if not url:
            return json.dumps({"error": f"Ferramenta Legal MCP desconhecida: {name}"}, ensure_ascii=False)

        resp = requests.post(
            url,
            headers=self._rest_headers(),
            json=arguments or {},
            timeout=_mcp_timeout(),
        )
        if resp.status_code != 200:
            return _truncate(
                json.dumps(
                    {"error": f"HTTP {resp.status_code} em {name}", "detail": resp.text[:500]},
                    ensure_ascii=False,
                )
            )
        try:
            payload = resp.json()
        except ValueError:
            return _truncate(resp.text)

        result = payload.get("result", payload) if isinstance(payload, dict) else payload
        if isinstance(result, str):
            return _truncate(result)
        return _truncate(json.dumps(result, ensure_ascii=False))

    # ------------------------------------------------------------------
    # Transporte MCP nativo (Streamable HTTP / STDIO)
    # ------------------------------------------------------------------
    @asynccontextmanager
    async def _open_session(self):
        from mcp import ClientSession

        transport = _mcp_transport()
        timeout = _mcp_timeout()

        if transport == "stdio":
            from mcp.client.stdio import StdioServerParameters, stdio_client

            command = os.environ.get("MCP_LEGAL_COMMAND", "").strip()
            if not command:
                raise RuntimeError("MCP_LEGAL_COMMAND não definido para transporte stdio.")
            args_raw = os.environ.get("MCP_LEGAL_ARGS", "").strip()
            args = shlex.split(args_raw) if args_raw else []
            params = StdioServerParameters(command=command, args=args)
            async with stdio_client(params) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await asyncio.wait_for(session.initialize(), timeout=timeout)
                    yield session
            return

        from mcp.client.streamable_http import streamablehttp_client

        url = _mcp_url()
        if not url:
            raise RuntimeError("MCP_LEGAL_URL não definida para transporte http.")
        headers: dict[str, str] = {}
        token = _mcp_token()
        if token:
            headers["Authorization"] = f"Bearer {token}"

        async with streamablehttp_client(
            url,
            headers=headers or None,
            timeout=timeout,
        ) as (read_stream, write_stream, _get_session_id):
            async with ClientSession(read_stream, write_stream) as session:
                await asyncio.wait_for(session.initialize(), timeout=timeout)
                yield session

    async def list_tools(self, *, force_refresh: bool = False) -> list[dict[str, Any]]:
        if not is_mcp_enabled():
            return []
        now = time.monotonic()
        if not force_refresh and self._cached_tools is not None and now < self._cache_expires_at:
            return self._cached_tools

        if _mcp_transport() == "rest":
            try:
                tools = self._rest_list_tools()
                self._cached_tools = tools
                self._cache_expires_at = now + TOOLS_CACHE_TTL_SECONDS
                self._last_error = None
                return tools
            except Exception as exc:
                self._last_error = str(exc)
                logger.warning("Legal MCP (REST) indisponível ao listar ferramentas: %s", exc)
                return []

        try:
            async with self._open_session() as session:
                response = await asyncio.wait_for(session.list_tools(), timeout=_mcp_timeout())
                tools = []
                for tool in response.tools:
                    schema = getattr(tool, "inputSchema", None) or {"type": "object", "properties": {}}
                    tools.append(
                        {
                            "name": tool.name,
                            "description": getattr(tool, "description", "") or "",
                            "input_schema": schema,
                        }
                    )
                self._cached_tools = tools
                self._cache_expires_at = now + TOOLS_CACHE_TTL_SECONDS
                self._last_error = None
                return tools
        except Exception as exc:
            self._last_error = str(exc)
            logger.warning("MCP jurídico indisponível ao listar ferramentas: %s", exc)
            return []

    async def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> str:
        if not is_mcp_enabled():
            return json.dumps({"error": "MCP desabilitado por configuração."}, ensure_ascii=False)
        if _mcp_transport() == "rest":
            try:
                output = self._rest_call_tool(name, arguments)
                self._last_error = None
                return output
            except Exception as exc:
                self._last_error = str(exc)
                logger.warning("Falha ao executar ferramenta Legal MCP (REST) '%s': %s", name, exc)
                return json.dumps({"error": f"Falha ao consultar Legal MCP ({name}): {exc}"}, ensure_ascii=False)

        try:
            async with self._open_session() as session:
                result = await asyncio.wait_for(
                    session.call_tool(name, arguments or {}),
                    timeout=_mcp_timeout(),
                )
                parts: list[str] = []
                for item in getattr(result, "content", []) or []:
                    text = getattr(item, "text", None)
                    if text is not None:
                        parts.append(str(text))
                    elif hasattr(item, "model_dump"):
                        parts.append(json.dumps(item.model_dump(), ensure_ascii=False))
                    else:
                        parts.append(str(item))
                output = "\n".join(parts).strip()
                if not output:
                    output = json.dumps({"ok": not getattr(result, "isError", False)}, ensure_ascii=False)
                self._last_error = None
                return _truncate(output)
        except Exception as exc:
            self._last_error = str(exc)
            logger.warning("Falha ao executar ferramenta MCP '%s': %s", name, exc)
            return json.dumps({"error": f"Falha ao consultar MCP ({name}): {exc}"}, ensure_ascii=False)

    def _run_sync(self, coro):
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(coro)
        import concurrent.futures

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, coro).result()

    def list_tools_sync(self, *, force_refresh: bool = False) -> list[dict[str, Any]]:
        if not is_mcp_enabled():
            return []
        if _mcp_transport() == "rest":
            now = time.monotonic()
            if not force_refresh and self._cached_tools is not None and now < self._cache_expires_at:
                return self._cached_tools
            try:
                tools = self._rest_list_tools()
                self._cached_tools = tools
                self._cache_expires_at = now + TOOLS_CACHE_TTL_SECONDS
                self._last_error = None
                return tools
            except Exception as exc:
                self._last_error = str(exc)
                logger.warning("Legal MCP (REST) indisponível ao listar ferramentas: %s", exc)
                return []
        return self._run_sync(self.list_tools(force_refresh=force_refresh))

    def call_tool_sync(self, name: str, arguments: dict[str, Any] | None = None) -> str:
        if not is_mcp_enabled():
            return json.dumps({"error": "MCP desabilitado por configuração."}, ensure_ascii=False)
        if _mcp_transport() == "rest":
            try:
                output = self._rest_call_tool(name, arguments)
                self._last_error = None
                return output
            except Exception as exc:
                self._last_error = str(exc)
                logger.warning("Falha ao executar ferramenta Legal MCP (REST) '%s': %s", name, exc)
                return json.dumps({"error": f"Falha ao consultar Legal MCP ({name}): {exc}"}, ensure_ascii=False)
        return self._run_sync(self.call_tool(name, arguments))

    def health_info(self) -> dict[str, Any]:
        enabled = is_mcp_enabled()
        transport = _mcp_transport()
        target = _mcp_url() if transport in ("rest", "http") else os.environ.get("MCP_LEGAL_COMMAND", "")
        tools = self.list_tools_sync() if enabled else []
        info: dict[str, Any] = {
            "enabled": enabled,
            "transport": transport,
            "target": target,
            "token_configured": bool(_mcp_token()),
            "tools_count": len(tools),
            "tools": [t["name"] for t in tools],
            "ready": bool(enabled and len(tools) > 0),
        }
        if self._last_error:
            info["last_error"] = self._last_error
        return info


legal_mcp_client = LegalMcpClient()
