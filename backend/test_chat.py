from io import BytesIO
import json
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from backend.main import app
from backend.pdf_documents import PdfPage


def sample_pdf(*page_texts: str) -> bytes:
    writer = PdfWriter()
    for text in page_texts:
        page = writer.add_blank_page(width=612, height=792)
        if not text:
            continue
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({
                NameObject("/F1"): DictionaryObject({
                    NameObject("/Type"): NameObject("/Font"),
                    NameObject("/Subtype"): NameObject("/Type1"),
                    NameObject("/BaseFont"): NameObject("/Helvetica"),
                }),
            }),
        })
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 14 Tf 72 720 Td ({text}) Tj ET".encode("ascii"))
        page.replace_contents(stream)
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


class ChatTests(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(TestClient(app))

    def test_pdf_extract_keeps_physical_page_numbers(self):
        response = self.client.post("/api/pdf/extract", content=sample_pdf("Shipping policy", "", "Returns policy"),
                                    headers={"Content-Type": "application/pdf"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), {"page_count": 3, "pages": [
            {"page": 1, "text": "Shipping policy"}, {"page": 3, "text": "Returns policy"},
        ]})

    def test_pdf_without_text_has_a_clear_error(self):
        response = self.client.post("/api/pdf/extract", content=sample_pdf(""), headers={"Content-Type": "application/pdf"})
        self.assertEqual(response.status_code, 422)
        self.assertIn("no selectable text", response.json()["detail"])

    def test_pdf_chat_passes_relevant_pages_and_conversation_history(self):
        passage = PdfPage(page=3, text="An unopened item can be returned within 30 days.")
        payload = {
            "messages": [{"role": "user", "content": "Can I return an unopened item?"},
                         {"role": "assistant", "content": "Yes. [p. 3]"},
                         {"role": "user", "content": "How long do I have?"}],
            "pages": [passage.model_dump()],
        }
        ollama = Mock()
        ollama.invoke.return_value = AIMessage(content="30 days. [p. 3]")
        with patch("backend.chat.ollama_model", return_value=ollama), patch("backend.chat.pdf_passages", return_value=[passage]) as search:
            response = self.client.post("/api/chat", json=payload)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), {"provider": "Ollama", "content": "30 days. [p. 3]", "passages": [passage.model_dump()]})
        self.assertIn("unopened item", search.call_args.args[1])
        messages = ollama.invoke.call_args.args[0]
        self.assertEqual(messages[-2].content, "Yes. [p. 3]")
        self.assertEqual(json.loads(messages[-1].content)["excerpts"], [passage.model_dump()])

    def test_pdf_chat_fallback_requires_explicit_permission(self):
        passage = PdfPage(page=1, text="Synthetic test data.")
        payload = {"messages": [{"role": "user", "content": "Summarize"}], "pages": [passage.model_dump()]}
        ollama = Mock()
        ollama.invoke.side_effect = ConnectionError
        openai = Mock()
        openai.invoke.return_value = AIMessage(content="Synthetic test data. [p. 1]")
        with (
            patch.dict("os.environ", {"OPENAI_API_KEY": "test-key", "INTELLIFLOW_OPENAI_MODEL": "test-model"}),
            patch("backend.chat.pdf_passages", return_value=[passage]),
            patch("backend.chat.ollama_model", return_value=ollama),
            patch("backend.chat.openai_model", return_value=openai) as fallback,
        ):
            denied = self.client.post("/api/chat", json=payload)
            self.assertEqual(denied.status_code, 502)
            fallback.assert_not_called()
            allowed = self.client.post("/api/chat", json={**payload, "allow_pdf_fallback": True})
            self.assertEqual(allowed.status_code, 200, allowed.text)
            self.assertEqual(allowed.json()["provider"], "OpenAI")
