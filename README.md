# IntelliAgentFlow

A low-code workflow automation prototype built with React Flow, FastAPI, and Pydantic. The first workflow turns invoice text into a structured record, checks it, and routes exceptions to human review.

## Run locally

Use Node.js 22.12+ and Python 3.11+. From the repository root, start the API:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python -m uvicorn backend.main:app --reload
```

In a second terminal, start the editor:

```sh
cd frontend
npm ci
npm run dev
```

## Try invoice processing

1. Open http://localhost:5173 and select **Run workflow** to try the sample invoice.
2. Select **Invoice document** to paste text or load a UTF-8 `.txt` file. The local extractor reads labeled lines such as `Invoice number: INV-2048`. Fields and examples are visible in the sample.
3. Change the sample total to `11900.00` and rerun to try the approval route. Review the flagged fields, then approve or reject. Valid and approved records can be downloaded as JSON.
4. If an older workflow is already saved, open the invoice example from the node library or visit http://localhost:5173/?example=invoice to use a separate browser slot.

Local checks cover required fields, date and supplier GSTIN formats, subtotal plus GST, and the listed GST rate when present. The prototype checks the submitted data and arithmetic. Registry verification, tax filing, PDF/OCR, email ingestion, and Nivaura or accounting connections remain outside this local workflow.

For unstructured **text**, select **AI · structured extraction** on the extractor node. This uses Ollama first and falls back to OpenAI if the request fails or the response is invalid. The default labeled-text extraction method runs locally.

The editor also supports generic text transforms, keyword branching, and approval nodes. Every downstream node accepts one incoming connection. Branching steps require both paths. Save stores the workflow and its current input text in this browser. Pending approvals are held in the local API process and expire after 30 minutes.

## Use a saved agent

Open **Agents** and save an agent with a name, system prompt, and optional model and tools. In **Builder**, add an **AI agent** node, select the saved agent in the inspector, and connect it between a source step and a downstream step. The agent receives the previous step's text or JSON and returns text to the workflow.

Run Ollama and pull its model (`ollama pull llama3.2`). Agents and AI invoice extraction use `http://localhost:11434` and `llama3.2` by default. Override these with `INTELLIFLOW_OLLAMA_URL` and `INTELLIFLOW_OLLAMA_MODEL` on the API server. Choose an Ollama model that supports tools when using agent tools.

For automatic OpenAI fallback, set `OPENAI_API_KEY` and `INTELLIFLOW_OPENAI_MODEL` on the API server. The agent’s optional model overrides only the OpenAI fallback model. Failed Ollama agent runs restart on OpenAI with the original input; tool calls remain limited to three per provider. Agent definitions are stored in the current browser. The built-in tools count words or read fields from labeled invoice text.

Use `npm run build` in `frontend/` to type-check the editor and create a production bundle. FastAPI's interactive API documentation is at http://127.0.0.1:8000/docs.
