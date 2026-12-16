import json
import os
import unittest
from unittest.mock import Mock, patch
from urllib.error import URLError

from fastapi import HTTPException
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from backend.agents import AgentConfig, run_agent
from backend.document_text import MAX_WORKFLOW_INPUT
from backend.invoices import extract_local, extract_with_ai
from backend.ollama import chat
from backend.retrieval import demo_index


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.agent = AgentConfig(id="test", name="Test", prompt="Summarize")

    def set_model_replies(self, model, *replies):
        chat = Mock()
        chat.bind_tools.return_value = chat
        chat.invoke.side_effect = replies
        model.return_value = chat
        return chat

    def test_agent_uses_ollama_without_openai_configuration(self):
        with patch("backend.chat_models.ChatOllama") as local, patch("backend.chat_models.ChatOpenAI") as fallback:
            self.set_model_replies(local, AIMessage(content="Local result"))
            self.assertEqual(run_agent(self.agent, "Input"), "Local result")
            fallback.assert_not_called()

    def test_agent_falls_back_with_original_input_and_openai_model(self):
        os.environ.update(OPENAI_API_KEY="test-key", INTELLIFLOW_OPENAI_MODEL="fallback-model")
        with patch("backend.chat_models.ChatOllama") as local, patch("backend.chat_models.ChatOpenAI") as fallback:
            self.set_model_replies(local, AIMessage(content=""))
            openai = self.set_model_replies(fallback, AIMessage(content="Fallback"))
            self.assertEqual(run_agent(self.agent, "Original"), "Fallback")
            self.assertEqual(fallback.call_args.kwargs["model"], "fallback-model")
            self.assertEqual(openai.invoke.call_args.args[0][1], HumanMessage(content="Original"))

    def test_ollama_tool_result_is_returned_to_model(self):
        self.agent.tools = {"count_words"}
        call = {"name": "count_words", "args": {"text": "one two"}, "id": "call_1"}
        with patch("backend.chat_models.ChatOllama") as local:
            chat = self.set_model_replies(local, AIMessage(content="", tool_calls=[call]), AIMessage(content="Two words"))
            self.assertEqual(run_agent(self.agent, "Count"), "Two words")
            self.assertEqual(
                chat.invoke.call_args.args[0][-1],
                ToolMessage(name="count_words", tool_call_id="call_1", content='{"words": 2}'),
            )

    def test_unavailable_tool_and_missing_fallback_report_error(self):
        call = {"name": "count_words", "args": {"text": "hello"}, "id": "call_1"}
        with patch("backend.chat_models.ChatOllama") as local, self.assertRaises(HTTPException) as error:
            self.set_model_replies(local, AIMessage(content="", tool_calls=[call]))
            run_agent(self.agent, "Input")
        self.assertEqual(error.exception.status_code, 503)

    def test_graph_retrieves_a_source_and_calls_a_second_tool(self):
        self.agent.tools = {"search_demo_docs", "count_words"}
        search = {"name": "search_demo_docs", "args": {"query": "unopened items"}, "id": "search"}
        count = {"name": "count_words", "args": {"text": "unopened items"}, "id": "count"}
        self.addCleanup(demo_index.cache_clear)

        with patch("backend.chat_models.ChatOllama") as local, patch("backend.retrieval.OllamaEmbeddings") as embeddings:
            embedder = embeddings.return_value
            embedder.embed_documents.side_effect = lambda texts: [
                [1.0, 0.0] if "unopened" in text else [0.0, 1.0] for text in texts
            ]
            embedder.embed_query.return_value = [1.0, 0.0]
            chat = self.set_model_replies(
                local, AIMessage(content="", tool_calls=[search]), AIMessage(content="", tool_calls=[count]),
                AIMessage(content="30 days [returns-policy.md]; 2 words"),
            )
            self.assertEqual(run_agent(self.agent, "Check the return period"), "30 days [returns-policy.md]; 2 words")
            retrieved = json.loads(chat.invoke.call_args_list[1].args[0][-1].content)
            self.assertEqual(retrieved[0]["source"], "returns-policy.md")
            self.assertIn("30 calendar days", retrieved[0]["text"])
            self.assertEqual(json.loads(chat.invoke.call_args.args[0][-1].content), {"words": 2})

    def test_graph_rejects_a_fourth_tool_call(self):
        self.agent.tools = {"count_words"}
        responses = [AIMessage(content="", tool_calls=[
            {"name": "count_words", "args": {"text": "hello"}, "id": str(turn)},
        ]) for turn in range(4)]
        with patch("backend.chat_models.ChatOllama") as local, self.assertRaises(HTTPException) as error:
            self.set_model_replies(local, *responses)
            run_agent(self.agent, "Input")
        self.assertEqual(error.exception.__cause__.detail, "The agent exceeded its tool-call limit.")

    def test_input_validation_does_not_call_a_provider(self):
        with patch("backend.chat_models.ChatOllama") as local, self.assertRaises(HTTPException) as error:
            run_agent(self.agent, "x" * (3 * MAX_WORKFLOW_INPUT + 1))
        self.assertEqual(error.exception.status_code, 422)
        local.assert_not_called()

    def test_ollama_failure_after_mcp_call_does_not_replay_on_openai(self):
        os.environ.update(OPENAI_API_KEY="test-key", INTELLIFLOW_OPENAI_MODEL="fallback-model")
        self.agent.mcpTools = {"mcp_lookup"}
        tools = {"mcp_lookup": {"name": "mcp_lookup", "description": "Lookup", "parameters": {"type": "object"}}}
        call = {"name": "mcp_lookup", "args": {"id": "test"}, "id": "call_1"}

        with (
            patch("backend.agents.list_tools", return_value=tools),
            patch("backend.agents.call_tool", return_value="found") as mcp_call,
            patch("backend.chat_models.ChatOllama") as local,
            patch("backend.chat_models.ChatOpenAI") as fallback,
            self.assertRaises(HTTPException) as error,
        ):
            self.set_model_replies(local, AIMessage(content="", tool_calls=[call]), ConnectionError("Ollama unavailable"))
            run_agent(self.agent, "Look up test")

        self.assertEqual(error.exception.detail, "Ollama agent request failed. Check the provider and model.")
        mcp_call.assert_awaited_once_with("mcp_lookup", {"id": "test"})
        fallback.assert_not_called()

    def test_invoice_uses_validated_ollama_record(self):
        invoice = extract_local("Invoice number: INV-1")
        with patch("backend.invoices.chat", return_value={"content": invoice.model_dump_json()}), patch("backend.invoices.extract_with_openai") as fallback:
            self.assertEqual(extract_with_ai("invoice"), invoice)
            fallback.assert_not_called()

    def test_invalid_invoice_falls_back(self):
        os.environ.update(OPENAI_API_KEY="test-key", INTELLIFLOW_OPENAI_MODEL="fallback-model")
        invoice = extract_local("Invoice number: INV-1")
        with patch("backend.invoices.chat", return_value={"content": "{}"}), patch("backend.invoices.extract_with_openai", return_value=invoice) as fallback:
            self.assertEqual(extract_with_ai("original"), invoice)
            fallback.assert_called_once_with("original")

    def test_long_invoice_combines_sections_and_flags_conflicting_values(self):
        first = extract_local("Invoice number: INV-1\nTotal: 100")
        last = extract_local("Supplier: Test Supplier\nTotal: 200")
        text = "Beginning " * 520 + "\n\n" + "Ending " * 750
        with patch("backend.invoices.extract_with_ollama", side_effect=[first, last]) as extract:
            invoice = extract_with_ai(text)
        self.assertEqual(extract.call_count, 2)
        self.assertEqual(invoice.invoice_number, "INV-1")
        self.assertEqual(invoice.supplier, "Test Supplier")
        self.assertIsNone(invoice.total)

    def test_ollama_network_failure_is_reported(self):
        with patch("backend.ollama.urlopen", side_effect=URLError("offline")), self.assertRaises(HTTPException) as error:
            chat([{"role": "user", "content": "hello"}])
        self.assertEqual(error.exception.status_code, 502)


if __name__ == "__main__":
    unittest.main()
