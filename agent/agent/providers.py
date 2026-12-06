"""Clientes de LLM multi-provedor: OpenAI (ChatGPT), DeepSeek, Google (Gemini) e Anthropic (Claude).

Todos os provedores usam HTTPS puro via `requests` (sem SDKs), lendo a chave da
variável de ambiente correspondente. Modelos configuráveis via env.

Provedores OpenAI-compatíveis (OpenAI e DeepSeek) compartilham o mesmo adapter.
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod

import requests

DEFAULT_MODELS = {
    "openai": os.environ.get("AGENT_MODEL_OPENAI", "gpt-4o-mini"),
    "deepseek": os.environ.get("AGENT_MODEL_DEEPSEEK", "deepseek-chat"),
    "gemini": os.environ.get("AGENT_MODEL_GEMINI", "gemini-2.0-flash"),
    "claude": os.environ.get("AGENT_MODEL_CLAUDE", "claude-sonnet-4-5"),
}

API_KEY_ENV = {
    "openai": "OPENAI_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "claude": "ANTHROPIC_API_KEY",
}

PROVIDERS = ("openai", "deepseek", "gemini", "claude")


class LLMError(RuntimeError):
    pass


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


class _OpenAICompatible(Provider):
    """Chat completions no formato OpenAI (/v1/chat/completions ou equivalente)."""

    base_url: str = ""

    def chat(self, system: str, user: str) -> str:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self.model,
            "temperature": self.temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        resp = requests.post(self.base_url, headers=headers, json=body, timeout=self.timeout)
        if resp.status_code != 200:
            raise LLMError(f"{self.name}: HTTP {resp.status_code} — {resp.text[:500]}")
        data = resp.json()
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError) as exc:
            raise LLMError(f"{self.name}: resposta inesperada: {str(data)[:500]}") from exc


class OpenAIProvider(_OpenAICompatible):
    name = "openai"
    base_url = "https://api.openai.com/v1/chat/completions"


class DeepSeekProvider(_OpenAICompatible):
    name = "deepseek"
    base_url = "https://api.deepseek.com/chat/completions"


class GeminiProvider(Provider):
    name = "gemini"

    def chat(self, system: str, user: str) -> str:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent"
        )
        headers = {"x-goog-api-key": self.api_key, "Content-Type": "application/json"}
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"temperature": self.temperature},
        }
        resp = requests.post(url, headers=headers, json=body, timeout=self.timeout)
        if resp.status_code != 200:
            raise LLMError(f"{self.name}: HTTP {resp.status_code} — {resp.text[:500]}")
        data = resp.json()
        try:
            return "".join(
                part.get("text", "")
                for part in data["candidates"][0]["content"]["parts"]
            )
        except (KeyError, IndexError) as exc:
            raise LLMError(f"{self.name}: resposta inesperada: {str(data)[:500]}") from exc


class ClaudeProvider(Provider):
    name = "claude"

    def chat(self, system: str, user: str) -> str:
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        body = {
            "model": self.model,
            "max_tokens": 8192,
            "temperature": self.temperature,
            "system": system,
            "messages": [{"role": "user", "content": user}],
        }
        resp = requests.post(
            "https://api.anthropic.com/v1/messages", headers=headers, json=body, timeout=self.timeout
        )
        if resp.status_code != 200:
            raise LLMError(f"{self.name}: HTTP {resp.status_code} — {resp.text[:500]}")
        data = resp.json()
        try:
            return "".join(block.get("text", "") for block in data["content"])
        except (KeyError, TypeError) as exc:
            raise LLMError(f"{self.name}: resposta inesperada: {str(data)[:500]}") from exc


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
