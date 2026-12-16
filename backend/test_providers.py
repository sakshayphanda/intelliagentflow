import os
import unittest
from unittest.mock import patch
from urllib.error import URLError

from fastapi import HTTPException

from backend.agents import AgentConfig, run_agent
from backend.invoices import extract_local, extract_with_ai
from backend.ollama import chat


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.agent = AgentConfig(id="test", name="Test", prompt="Summarize")

    def test_agent_uses_ollama_without_openai_configuration(self):
        with patch("backend.agents.chat", return_value={"content": "Local result"}), patch("backend.agents.send_request") as fallback:
            self.assertEqual(run_agent(self.agent, "Input"), "Local result")
            fallback.assert_not_called()

    def test_agent_falls_back_with_original_input_and_openai_model(self):
        os.environ.update(OPENAI_API_KEY="test-key", INTELLIFLOW_OPENAI_MODEL="fallback-model")
        response = {"output": [{"type": "message", "content": [{"type": "output_text", "text": "Fallback"}]}]}
        with patch("backend.agents.chat", return_value={"content": ""}), patch("backend.agents.send_request", return_value=response) as fallback:
            self.assertEqual(run_agent(self.agent, "Original"), "Fallback")
            payload = fallback.call_args.args[1]
            self.assertEqual(payload["model"], "fallback-model")
            self.assertEqual(payload["input"], [{"role": "user", "content": "Original"}])

    def test_ollama_tool_result_is_returned_to_model(self):
        self.agent.tools = {"count_words"}
        responses = [
            {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "count_words", "arguments": {"text": "one two"}}}]},
            {"content": "Two words"},
        ]
        with patch("backend.agents.chat", side_effect=responses) as local:
            self.assertEqual(run_agent(self.agent, "Count"), "Two words")
            self.assertEqual(local.call_args.args[0][-1], {"role": "tool", "tool_name": "count_words", "content": '{"words": 2}'})

    def test_unavailable_tool_and_missing_fallback_report_error(self):
        response = {"tool_calls": [{"function": {"name": "count_words", "arguments": {"text": "hello"}}}]}
        with patch("backend.agents.chat", return_value=response), self.assertRaises(HTTPException) as error:
            run_agent(self.agent, "Input")
        self.assertEqual(error.exception.status_code, 503)

    def test_input_validation_does_not_call_a_provider(self):
        with patch("backend.agents.chat") as local, self.assertRaises(HTTPException) as error:
            run_agent(self.agent, "x" * 10001)
        self.assertEqual(error.exception.status_code, 422)
        local.assert_not_called()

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

    def test_ollama_network_failure_is_reported(self):
        with patch("backend.ollama.urlopen", side_effect=URLError("offline")), self.assertRaises(HTTPException) as error:
            chat([{"role": "user", "content": "hello"}])
        self.assertEqual(error.exception.status_code, 502)


if __name__ == "__main__":
    unittest.main()
