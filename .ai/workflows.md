# Workflow editor

- IntelliAgentFlow is a low-code AI automation platform. Invoice processing is the first use case, with Nivaura intended for business testing.
- React Flow lives in `frontend/`. FastAPI executes the DAG in `backend/main.py`. Vite proxies `/api` to port 8000. Invoice extraction and validation live in `backend/invoices.py`.
- One Input and at least one Output are required. Each downstream node accepts one incoming edge. Conditions and invoice checks require both output ports.
- Invoice extraction emits a typed record. The validation step routes checks with issues to review. Approval resumes the same execution from a one-time, in-memory token. Rejection skips downstream steps.
- Local extraction reads labeled text. AI extraction is opt-in and uses Ollama first, then OpenAI on failure; the stored extraction value remains `openai` for compatibility. The invoice workflow exports local JSON. The editor saves the workflow and input in browser storage.
- Keep the editor composed of focused UI components in `frontend/src/editor/`, with graph editing and run state in separate hooks. Keep graph validation and step execution in separate functions.
- Reusable agents are stored in the browser. An AI agent node saves the agent ID and each run sends the referenced configuration to FastAPI. Both providers can call only the configured built-in text tools. Ollama defaults to localhost:11434 and llama3.2 (`INTELLIFLOW_OLLAMA_URL` / `INTELLIFLOW_OLLAMA_MODEL`). OpenAI fallback uses `OPENAI_API_KEY` and `INTELLIFLOW_OPENAI_MODEL`; agent model overrides apply only to OpenAI.
