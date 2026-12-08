"""Testes unitários para RAG (pgvector), embeddings, MCP client e tool calling multi-provedor."""

from __future__ import annotations

import json
import os
import unittest
from unittest.mock import MagicMock, patch

from agent import embeddings, mcp_client, prompt, providers, rag


class ChunkingAndEmbeddingsTests(unittest.TestCase):
    def test_chunk_text_preserves_paragraphs_and_splits_long_text(self) -> None:
        text = "\n\n".join([f"PARÁGRAFO {i}: " + ("fundamentação trabalhista " * 20) for i in range(6)])
        chunks = rag.chunk_text(text, chunk_size=600, overlap=80)
        self.assertGreater(len(chunks), 2)
        for chunk in chunks:
            self.assertLessEqual(len(chunk), 600)
            self.assertTrue(chunk.strip())

    def test_chunk_text_empty_returns_empty_list(self) -> None:
        self.assertEqual(rag.chunk_text("   \n\n "), [])

    def test_resolve_embedding_provider_auto(self) -> None:
        with patch.dict(os.environ, {"EMBEDDING_PROVIDER": "auto", "OPENAI_API_KEY": "sk-test"}, clear=True):
            self.assertEqual(embeddings.resolve_embedding_provider(), "openai")
        with patch.dict(os.environ, {"EMBEDDING_PROVIDER": "auto", "GEMINI_API_KEY": "gm-test"}, clear=True):
            self.assertEqual(embeddings.resolve_embedding_provider(), "gemini")
        with patch.dict(os.environ, {"EMBEDDING_PROVIDER": "auto"}, clear=True):
            self.assertIsNone(embeddings.resolve_embedding_provider())

    def test_embed_texts_openai_mock(self) -> None:
        fake_resp = MagicMock(status_code=200)
        fake_resp.json.return_value = {
            "data": [
                {"index": 1, "embedding": [0.2, 0.3]},
                {"index": 0, "embedding": [0.1, 0.9]},
            ]
        }
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test", "EMBEDDING_PROVIDER": "openai"}, clear=True):
            with patch("agent.embeddings.requests.post", return_value=fake_resp) as post_mock:
                vecs = embeddings.embed_texts(["a", "b"])
        self.assertEqual(vecs, [[0.1, 0.9], [0.2, 0.3]])
        post_mock.assert_called_once()

    def test_search_similar_returns_empty_without_office_id(self) -> None:
        self.assertEqual(rag.search_similar("rescisão indireta", office_id=None), [])


class ToolCallingProvidersTests(unittest.TestCase):
    SAMPLE_TOOLS = [
        {
            "name": "cnpj_processos",
            "description": "Busca processos por CNPJ no DJEN.",
            "input_schema": {
                "$schema": "http://json-schema.org/draft-07/schema#",
                "type": "object",
                "properties": {"cnpj": {"type": "string"}},
                "required": ["cnpj"],
                "additionalProperties": False,
            },
        }
    ]

    def test_openai_tool_loop_executes_tool_and_returns_final_text(self) -> None:
        first = MagicMock(status_code=200)
        first.json.return_value = {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": "call_1",
                                "type": "function",
                                "function": {
                                    "name": "cnpj_processos",
                                    "arguments": json.dumps({"cnpj": "12345678000199"}),
                                },
                            }
                        ],
                    }
                }
            ]
        }
        second = MagicMock(status_code=200)
        second.json.return_value = {
            "choices": [{"message": {"role": "assistant", "content": "PETICAO FINAL COM MCP"}}]
        }

        called: list[tuple[str, dict]] = []

        def executor(name: str, args: dict) -> str:
            called.append((name, args))
            return json.dumps({"processos": ["0001234-56.2025.5.02.0001"]})

        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}, clear=True):
            provider = providers.get_provider("openai")
            with patch("agent.providers.requests.post", side_effect=[first, second]):
                text, used = provider.chat_with_tools("sys", "usr", self.SAMPLE_TOOLS, executor)

        self.assertEqual(text, "PETICAO FINAL COM MCP")
        self.assertEqual(used, ["cnpj_processos"])
        self.assertEqual(called, [("cnpj_processos", {"cnpj": "12345678000199"})])

    def test_gemini_tool_loop_cleans_schema_and_executes_tool(self) -> None:
        first = MagicMock(status_code=200)
        first.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "role": "model",
                        "parts": [
                            {"functionCall": {"name": "cnpj_processos", "args": {"cnpj": "123"}}}
                        ],
                    }
                }
            ]
        }
        second = MagicMock(status_code=200)
        second.json.return_value = {
            "candidates": [{"content": {"role": "model", "parts": [{"text": "PETICAO GEMINI"}]}}]
        }

        with patch.dict(os.environ, {"GEMINI_API_KEY": "gm-test"}, clear=True):
            provider = providers.get_provider("gemini")
            with patch("agent.providers.requests.post", side_effect=[first, second]) as post_mock:
                text, used = provider.chat_with_tools(
                    "sys", "usr", self.SAMPLE_TOOLS, lambda n, a: "ok"
                )

        self.assertEqual(text, "PETICAO GEMINI")
        self.assertEqual(used, ["cnpj_processos"])
        sent_params = post_mock.call_args_list[0].kwargs["json"]["tools"][0]["functionDeclarations"][0]["parameters"]
        self.assertNotIn("$schema", sent_params)
        self.assertNotIn("additionalProperties", sent_params)

    def test_claude_tool_loop_executes_tool(self) -> None:
        first = MagicMock(status_code=200)
        first.json.return_value = {
            "content": [
                {
                    "type": "tool_use",
                    "id": "toolu_1",
                    "name": "cnpj_processos",
                    "input": {"cnpj": "999"},
                }
            ]
        }
        second = MagicMock(status_code=200)
        second.json.return_value = {
            "content": [{"type": "text", "text": "PETICAO CLAUDE"}]
        }

        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "ak-test"}, clear=True):
            provider = providers.get_provider("claude")
            with patch("agent.providers.requests.post", side_effect=[first, second]):
                text, used = provider.chat_with_tools(
                    "sys", "usr", self.SAMPLE_TOOLS, lambda n, a: "ok"
                )

        self.assertEqual(text, "PETICAO CLAUDE")
        self.assertEqual(used, ["cnpj_processos"])


class PromptAndMcpFallbackTests(unittest.TestCase):
    def test_build_chat_prompt_includes_rag_context(self) -> None:
        built = prompt.build_chat_prompt(
            "PETICAO ATUAL",
            "Reforce a tese de rescisão indireta",
            rag_context=[{"document_name": "modelo_rescisao.docx", "content": "Art. 483 CLT", "score": 0.87}],
        )
        self.assertIn("PRECEDENTES E MODELOS DO ACERVO DO ESCRITÓRIO (RAG", built)
        self.assertIn("modelo_rescisao.docx", built)
        self.assertIn("Art. 483 CLT", built)

    def test_mcp_disabled_returns_empty_tools(self) -> None:
        client = mcp_client.LegalMcpClient()
        with patch.dict(os.environ, {"MCP_ENABLED": "false"}, clear=False):
            self.assertEqual(client.list_tools_sync(), [])
            info = client.health_info()
            self.assertFalse(info["enabled"])
            self.assertFalse(info["ready"])

    def test_mcp_rest_discovers_openapi_and_calls_endpoint_with_bearer(self) -> None:
        openapi_resp = MagicMock(status_code=200)
        openapi_resp.json.return_value = {
            "servers": [{"url": "https://api.mcp.ai"}],
            "paths": {
                "/api/legal/cnpj/consultar": {
                    "post": {
                        "operationId": "cnpj_consultar",
                        "summary": "Consulta cadastral de CNPJ",
                        "requestBody": {
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {"cnpj": {"type": "string"}},
                                        "required": ["cnpj"],
                                    }
                                }
                            }
                        },
                    }
                }
            },
        }
        call_resp = MagicMock(status_code=200)
        call_resp.json.return_value = {
            "ok": True,
            "tool": "cnpj_consultar",
            "result": {"razao_social": "EMPRESA EXEMPLO LTDA"},
        }

        client = mcp_client.LegalMcpClient()
        env = {
            "MCP_ENABLED": "true",
            "MCP_LEGAL_TRANSPORT": "rest",
            "MCP_LEGAL_URL": "https://api.mcp.ai/api/legal",
            "MCP_LEGAL_TOKEN": "sk_live_test_token",
        }
        with patch.dict(os.environ, env, clear=False):
            with patch("agent.mcp_client.requests.get", return_value=openapi_resp):
                tools = client.list_tools_sync(force_refresh=True)
            self.assertEqual(len(tools), 1)
            self.assertEqual(tools[0]["name"], "cnpj_consultar")

            with patch("agent.mcp_client.requests.post", return_value=call_resp) as post_mock:
                output = client.call_tool_sync("cnpj_consultar", {"cnpj": "00000000000191"})

        self.assertIn("EMPRESA EXEMPLO LTDA", output)
        self.assertEqual(
            post_mock.call_args.kwargs["headers"]["Authorization"],
            "Bearer sk_live_test_token",
        )
        self.assertEqual(
            post_mock.call_args.args[0],
            "https://api.mcp.ai/api/legal/cnpj/consultar",
        )


if __name__ == "__main__":
    unittest.main()
