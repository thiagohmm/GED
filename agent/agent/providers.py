"""Clientes de LLM multi-provedor: OpenAI (ChatGPT), DeepSeek, Google (Gemini) e Anthropic (Claude).

Todos os provedores usam HTTPS puro via `requests` (sem SDKs), lendo a chave da
variável de ambiente correspondente. Modelos configuráveis via env.

Suportam tanto `chat(system, user)` quanto `chat_with_tools(...)` para loop
multi-turno de chamadas a ferramentas MCP.
"""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import Any

import requests

DEFAULT_MODELS = {
    "openai": os.environ.get("AGENT_MODEL_OPENAI", "gpt-4o-mini"),
    "deepseek": os.environ.get("AGENT_MODEL_DEEPSEEK", "deepseek-chat"),
    "gemini": os.environ.get("AGENT_MODEL_GEMINI", "gemini-3.8-flash"),
    "claude": os.environ.get("AGENT_MODEL_CLAUDE", "claude-sonnet-4-5"),
}

API_KEY_ENV = {
    "openai": "OPENAI_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "claude": "ANTHROPIC_API_KEY",
}

PROVIDERS = ("openai", "deepseek", "gemini", "claude")

ToolExecutor = Callable[[str, dict[str, Any]], str]


class LLMError(RuntimeError):
    pass


def _clean_schema_for_gemini(schema: Any) -> Any:
    """Remove chaves de JSON Schema não aceitas pela API Gemini e normaliza arrays sem items."""
    if isinstance(schema, list):
        return [_clean_schema_for_gemini(item) for item in schema]
    if not isinstance(schema, dict):
        return schema
    disallowed = {
        "$schema",
        "additionalProperties",
        "title",
        "default",
        "$defs",
        "definitions",
        "examples",
        "example",
    }
    cleaned: dict[str, Any] = {}
    for key, value in schema.items():
        if key in disallowed:
            continue
        if key == "type" and isinstance(value, list):
            non_null = [t for t in value if t != "null"]
            cleaned[key] = non_null[0] if non_null else "string"
            continue
        cleaned[key] = _clean_schema_for_gemini(value)
    if "type" not in cleaned and "properties" in cleaned:
        cleaned["type"] = "object"
    if cleaned.get("type") == "array" and "items" not in cleaned:
        cleaned["items"] = {"type": "string"}
    return cleaned


class Provider(ABC):
    name: str

    def __init__(self, model: str | None = None, temperature: float = 0.2, timeout: int = 180):
        self.model = model or DEFAULT_MODELS[self.name]
        self.temperature = temperature
        self.timeout = timeout
        env = API_KEY_ENV[self.name]
        self.api_key = os.environ.get(env, "")
        if not self.api_key:
            raise LLMError(
                f"Variável de ambiente {env} não definida. "
                f"Obtenha uma chave em https://platform.openai.com (OpenAI), "
                f"https://platform.deepseek.com (DeepSeek), "
                f"https://aistudio.google.com (Gemini) ou https://console.anthropic.com (Claude)."
            )

    @abstractmethod
    def chat(self, system: str, user: str) -> str: ...

    def chat_with_tools(
        self,
        system: str,
        user: str,
        tools: list[dict[str, Any]],
        tool_executor: ToolExecutor,
        max_rounds: int = 6,
    ) -> tuple[str, list[str]]:
        """Executa chat com suporte a tool calling. Retorna (texto_final, nomes_ferramentas_usadas)."""
        if not tools:
            return self.chat(system, user), []
        return self._run_tool_loop(system, user, tools, tool_executor, max_rounds)

    @abstractmethod
    def _run_tool_loop(
        self,
        system: str,
        user: str,
        tools: list[dict[str, Any]],
        tool_executor: ToolExecutor,
        max_rounds: int,
    ) -> tuple[str, list[str]]: ...


class _OpenAICompatible(Provider):
    """Chat completions no formato OpenAI (/v1/chat/completions ou equivalente)."""

    base_url: str = ""

    def _post(self, body: dict[str, Any]) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        resp = requests.post(self.base_url, headers=headers, json=body, timeout=self.timeout)
        if resp.status_code != 200:
            raise LLMError(f"{self.name}: HTTP {resp.status_code} — {resp.text[:500]}")
        return resp.json()

    def chat(self, system: str, user: str) -> str:
        body = {
            "model": self.model,
            "temperature": self.temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        data = self._post(body)
        try:
            return data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError) as exc:
            raise LLMError(f"{self.name}: resposta inesperada: {str(data)[:500]}") from exc

    def _run_tool_loop(
        self,
        system: str,
        user: str,
        tools: list[dict[str, Any]],
        tool_executor: ToolExecutor,
        max_rounds: int,
    ) -> tuple[str, list[str]]:
        openai_tools = [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t.get("description", ""),
                    "parameters": t.get("input_schema") or {"type": "object", "properties": {}},
                },
            }
            for t in tools
        ]
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        used: list[str] = []

        for round_idx in range(max_rounds + 1):
            body: dict[str, Any] = {
                "model": self.model,
                "temperature": self.temperature,
                "messages": messages,
            }
            if round_idx < max_rounds:
                body["tools"] = openai_tools
                body["tool_choice"] = "auto"

            data = self._post(body)
            try:
                msg = data["choices"][0]["message"]
            except (KeyError, IndexError) as exc:
                raise LLMError(f"{self.name}: resposta inesperada: {str(data)[:500]}") from exc

            tool_calls = msg.get("tool_calls") or []
            if not tool_calls or round_idx >= max_rounds:
                return (msg.get("content") or ""), used

            messages.append(msg)
            for tc in tool_calls:
                fn = tc.get("function") or {}
                fn_name = fn.get("name", "")
                raw_args = fn.get("arguments", "{}")
                try:
                    args = json.loads(raw_args) if isinstance(raw_args, str) else (raw_args or {})
                except json.JSONDecodeError:
                    args = {}
                used.append(fn_name)
                result_text = tool_executor(fn_name, args)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.get("id", fn_name),
                        "content": result_text,
                    }
                )

        return "", used


class OpenAIProvider(_OpenAICompatible):
    name = "openai"
    base_url = "https://api.openai.com/v1/chat/completions"


class DeepSeekProvider(_OpenAICompatible):
    name = "deepseek"
    base_url = "https://api.deepseek.com/chat/completions"


class GeminiProvider(Provider):
    name = "gemini"

    def _post(self, body: dict[str, Any]) -> dict[str, Any]:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent"
        )
        headers = {"x-goog-api-key": self.api_key, "Content-Type": "application/json"}
        resp = requests.post(url, headers=headers, json=body, timeout=self.timeout)
        if resp.status_code != 200:
            raise LLMError(f"{self.name}: HTTP {resp.status_code} — {resp.text[:500]}")
        return resp.json()

    def chat(self, system: str, user: str) -> str:
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"temperature": self.temperature},
        }
        data = self._post(body)
        try:
            return "".join(
                part.get("text", "")
                for part in data["candidates"][0]["content"]["parts"]
            )
        except (KeyError, IndexError) as exc:
            raise LLMError(f"{self.name}: resposta inesperada: {str(data)[:500]}") from exc

    def _run_tool_loop(
        self,
        system: str,
        user: str,
        tools: list[dict[str, Any]],
        tool_executor: ToolExecutor,
        max_rounds: int,
    ) -> tuple[str, list[str]]:
        declarations = [
            {
                "name": t["name"],
                "description": t.get("description", ""),
                "parameters": _clean_schema_for_gemini(
                    t.get("input_schema") or {"type": "object", "properties": {}}
                ),
            }
            for t in tools
        ]
        contents: list[dict[str, Any]] = [{"role": "user", "parts": [{"text": user}]}]
        used: list[str] = []

        for round_idx in range(max_rounds + 1):
            body: dict[str, Any] = {
                "systemInstruction": {"parts": [{"text": system}]},
                "contents": contents,
                "generationConfig": {"temperature": self.temperature},
            }
            if round_idx < max_rounds:
                body["tools"] = [{"functionDeclarations": declarations}]

            data = self._post(body)
            try:
                content = data["candidates"][0]["content"]
                parts = content.get("parts") or []
            except (KeyError, IndexError) as exc:
                raise LLMError(f"{self.name}: resposta inesperada: {str(data)[:500]}") from exc

            fn_calls = [p["functionCall"] for p in parts if "functionCall" in p]
            if not fn_calls or round_idx >= max_rounds:
                return "".join(p.get("text", "") for p in parts), used

            contents.append(content)
            response_parts: list[dict[str, Any]] = []
            for call in fn_calls:
                fn_name = call.get("name", "")
                args = call.get("args") or {}
                used.append(fn_name)
                result_text = tool_executor(fn_name, args)
                response_parts.append(
                    {
                        "functionResponse": {
                            "name": fn_name,
                            "response": {"result": result_text},
                        }
                    }
                )
            contents.append({"role": "user", "parts": response_parts})

        return "", used


class ClaudeProvider(Provider):
    name = "claude"

    def _post(self, body: dict[str, Any]) -> dict[str, Any]:
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        resp = requests.post(
            "https://api.anthropic.com/v1/messages", headers=headers, json=body, timeout=self.timeout
        )
        if resp.status_code != 200:
            raise LLMError(f"{self.name}: HTTP {resp.status_code} — {resp.text[:500]}")
        return resp.json()

    def chat(self, system: str, user: str) -> str:
        body = {
            "model": self.model,
            "max_tokens": 8192,
            "temperature": self.temperature,
            "system": system,
            "messages": [{"role": "user", "content": user}],
        }
        data = self._post(body)
        try:
            return "".join(block.get("text", "") for block in data["content"])
        except (KeyError, TypeError) as exc:
            raise LLMError(f"{self.name}: resposta inesperada: {str(data)[:500]}") from exc

    def _run_tool_loop(
        self,
        system: str,
        user: str,
        tools: list[dict[str, Any]],
        tool_executor: ToolExecutor,
        max_rounds: int,
    ) -> tuple[str, list[str]]:
        claude_tools = [
            {
                "name": t["name"],
                "description": t.get("description", ""),
                "input_schema": t.get("input_schema") or {"type": "object", "properties": {}},
            }
            for t in tools
        ]
        messages: list[dict[str, Any]] = [{"role": "user", "content": user}]
        used: list[str] = []

        for round_idx in range(max_rounds + 1):
            body: dict[str, Any] = {
                "model": self.model,
                "max_tokens": 8192,
                "temperature": self.temperature,
                "system": system,
                "messages": messages,
            }
            if round_idx < max_rounds:
                body["tools"] = claude_tools

            data = self._post(body)
            content = data.get("content")
            if not isinstance(content, list):
                raise LLMError(f"{self.name}: resposta inesperada: {str(data)[:500]}")

            tool_uses = [b for b in content if b.get("type") == "tool_use"]
            if not tool_uses or round_idx >= max_rounds:
                return "".join(b.get("text", "") for b in content if b.get("type") == "text"), used

            messages.append({"role": "assistant", "content": content})
            tool_results: list[dict[str, Any]] = []
            for tu in tool_uses:
                fn_name = tu.get("name", "")
                args = tu.get("input") or {}
                used.append(fn_name)
                result_text = tool_executor(fn_name, args)
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": tu.get("id", fn_name),
                        "content": result_text,
                    }
                )
            messages.append({"role": "user", "content": tool_results})

        return "", used


_REGISTRY = {
    "openai": OpenAIProvider,
    "deepseek": DeepSeekProvider,
    "gemini": GeminiProvider,
    "claude": ClaudeProvider,
}


def get_provider(name: str, model: str | None = None, temperature: float = 0.2) -> Provider:
    key = name.strip().lower()
    if key not in _REGISTRY:
        raise LLMError(f"Provedor desconhecido: {name}. Use: {', '.join(PROVIDERS)}")
    return _REGISTRY[key](model=model, temperature=temperature)
