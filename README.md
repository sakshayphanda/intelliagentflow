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
2. Select **Invoice document** to paste text or load a UTF-8 `.txt` file or a PDF with selectable text. Workflow PDFs support up to 5 MB, 40 pages, and 60,000 extracted characters. Imported text stays editable in the Input node. The local invoice extractor reads labeled lines such as `Invoice number: INV-2048`.
3. Change the sample total to `11900.00` and rerun to try the approval route. Review the flagged fields, then approve or reject. Valid and approved records can be downloaded as JSON.
4. If an older workflow is already saved, open the invoice example from the node library or visit http://localhost:5173/?example=invoice to use a separate browser slot.

Local checks cover required fields, date and supplier GSTIN formats, subtotal plus GST, and the listed GST rate when present. The prototype checks the submitted data and arithmetic. Registry verification, tax filing, OCR for scanned PDFs, email ingestion, and Nivaura or accounting connections remain outside this local workflow.

For unstructured **text**, select **AI · structured extraction** on the extractor node. This uses Ollama first and falls back to OpenAI if the request fails or the response is invalid. The default labeled-text extraction method runs locally.

Run the invoice evaluation suite from the repository root with `.venv/bin/python -m unittest -v backend.test_invoice_workflow`. Four synthetic cases check exact extracted fields, review routing, and approval and rejection behavior through the API. The suite exercises labeled-text extraction without a running server or model credentials.

Select **Validate invoice → Invoice policy evidence** to attach passages from the fictional accounts-payable policy. **Local keyword search** works offline. **Hybrid search with Ollama** requires the embedding model. Expand **Policy evidence** in the review or export. The downloaded JSON includes the same citations. Python validation controls review routing.

## Chat with a PDF

Open **Chat** for a conversation, or use **Attach PDF** to ask about a document. PDF chat retrieves excerpts using the configured Ollama embedding model (`ollama pull all-minilm` for the default) and lets you expand the excerpts with their original page numbers. Chat accepts one PDF at a time, up to 5 MB, 40 pages, and 60,000 extracted characters. Image-only scans require OCR before upload. The browser keeps the conversation and extracted text in memory until refresh. The API receives the extracted text for each question and builds the index in memory for that request.

Chat uses Ollama first. General chat can fall back to configured OpenAI. PDF chat only allows this when you select **Allow OpenAI fallback for PDF excerpts**. That option permits the current question, recent messages, and retrieved excerpts to go to OpenAI. Chat does not send LangSmith traces.

The editor also supports generic text transforms, keyword branching, and approval nodes. Every downstream node accepts one incoming connection. Branching steps require both paths. Use **New workflow** to start a draft and **Save** to store it and its input text in this browser. Choose a workflow under **Saved workflows** to edit or delete it. Pending approvals are held in the local API process and expire after 30 minutes.

## Use a saved agent

Open **Agents** and save an agent with a name, system prompt, and optional model and tools. In **Builder**, add an **AI agent** node, select the saved agent in the inspector, and connect it between a source step and a downstream step. LangChain sends the previous step's text or JSON and the selected tool definitions to the model. The agent returns text to the workflow.

For inputs over 10,000 characters, AI agents gather relevant notes from overlapping sections before producing one result. Agent tools are available during the final pass. Use this mode for summaries and focused questions. The final pass works from those notes, so exact full-document counts and verbatim transformations require access to the original text. AI invoice extraction processes long input by section and leaves conflicting fields blank for validation.

Run Ollama and pull its model (`ollama pull llama3.2`). Agents and AI invoice extraction use `http://localhost:11434` and `llama3.2` by default. Override these with `INTELLIFLOW_OLLAMA_URL` and `INTELLIFLOW_OLLAMA_MODEL` on the API server. Choose an Ollama model that supports tools when using agent tools.

For automatic OpenAI fallback, set `OPENAI_API_KEY` and `INTELLIFLOW_OPENAI_MODEL` on the API server. The agent’s optional model overrides only the OpenAI fallback model. Failed Ollama agent runs restart on OpenAI with the original input; tool calls remain limited to three per provider. Agent definitions are stored in the current browser. The built-in tools count words or read fields from labeled invoice text.

To connect tools from a trusted MCP server, set `INTELLIFLOW_MCP_URL` to its Streamable HTTP endpoint and `INTELLIFLOW_MCP_TOOLS` to a comma-separated list of approved, read-only tool names. Tools must declare `readOnlyHint: true` and return text or JSON. For example, start the API with:

```sh
INTELLIFLOW_MCP_URL=http://127.0.0.1:9000/mcp INTELLIFLOW_MCP_TOOLS=lookup_status .venv/bin/python -m uvicorn backend.main:app --reload
```

In **Agents**, click **Load MCP tools**, select the tools for that agent, and save. Ollama and the OpenAI fallback can use the selected tools. Once Ollama attempts an MCP call, a failure ends the run so fallback cannot replay the external call. This version supports one server without interactive authentication.

## Try the document search agent

1. Run `ollama pull all-minilm` to install the local embedding model. `INTELLIFLOW_EMBEDDING_MODEL` overrides the model on the API server.
2. In **Agents**, enable **Search demo documents** and **Word count**. Use this system prompt: `Use Search demo documents to answer policy questions from the retrieved passages and cite the source filename. If the passages do not answer the question, say so. If asked to count a phrase, use Word count after the search result arrives. Request at most one tool per reply.`
3. In **Builder**, connect **Input → AI agent → Output**, select the saved agent, and run with `How long do I have to return an unopened item? Also count the words in “unopened item”.` The demo policy gives 30 calendar days after delivery, cites `returns-policy.md`, and the phrase has two words.

LangGraph routes an agent turn from the model to a selected tool and back to the model until it returns an answer or reaches the tool limit. The search tool splits the bundled Markdown policies, embeds the chunks with Ollama, and retrieves the two nearest chunks from an in-memory index. The visual workflow still runs in FastAPI. The demo has no persistent vector database or cross-run agent memory.

To send an interview demo trace to LangSmith, set `LANGSMITH_TRACING=true`, `LANGSMITH_API_KEY`, and the applicable LangSmith project or agent environment on the API server. Use `LANGSMITH_HIDE_INPUTS=true` and `LANGSMITH_HIDE_OUTPUTS=true` to omit prompt and document text from trace inputs and outputs. Restart the API and look for `IntelliAgentFlow agent` with its model and tool steps. See the [LangSmith setup guide](https://docs.langchain.com/langsmith/trace-with-langgraph).

Use `npm run build` in `frontend/` to type-check the editor and create a production bundle. FastAPI's interactive API documentation is at http://127.0.0.1:8000/docs.

## Backend walkthrough

**Start with an invoice that needs review.** Set the sample total to `11900.00`, then follow the run through these files.

1. [`main.py`](backend/main.py) receives the workflow at `POST /api/run`. `prepare_execution()` validates the graph and orders each step after its input. `advance()` follows that order until the run finishes or needs approval.
2. [`invoices.py`](backend/invoices.py) extracts a typed `Invoice`. The local parser reads labeled lines. In AI mode, `extract_with_ai()` tries Ollama first through [`ollama.py`](backend/ollama.py). OpenAI fallback uses the same invoice schema. `check_invoice()` applies the business rules and reconciles the amounts in Python.
3. [`main.py`](backend/main.py) stops at the approval step and returns a token. `review()` consumes the token and resumes the run. A rejection skips downstream steps. An approval exports the invoice with its issues and any attached policy citations.

**Follow an agent run next.** In [`agents.py`](backend/agents.py), `run_agent()` loads the selected tools and starts the graph. `ask_model()` produces an answer or a tool request. `run_requested_tool()` checks the call limit, runs the selected tool, and adds the result to the conversation for the next model turn. OpenAI fallback starts from the original input, so the runner stops after an MCP attempt to avoid replaying it.

**Follow a PDF Chat turn.** [`chat.py`](backend/chat.py) retrieves excerpts, attaches them to the latest question, and asks Ollama for a reply. The request must permit sending excerpts before Chat can fall back to OpenAI. [`chat_models.py`](backend/chat_models.py) creates the model clients shared by Chat and agents.

## Interview lab

Run these commands from the repository root. The 48 training and 32 test invoices use separate synthetic suppliers and layouts. Reports include per-field accuracy, schema validity, review and unsafe-export counts, and p95 latency.

```sh
.venv/bin/python -m labs.benchmark invoice
INTELLIFLOW_OLLAMA_MODEL=gpt-oss:20b .venv/bin/python -m labs.benchmark invoice --methods local ollama
.venv/bin/python -m labs.benchmark retrieval --methods lexical vector hybrid
```

Choose an installed Ollama model. Add `openai` to `--methods` with the documented OpenAI variables to evaluate that provider independently. Supply `--openai-rates INPUT OUTPUT` in USD per million tokens to estimate cost per invoice from reported usage. Use `--limit 2` for an extraction smoke test.

The retrieval set has 18 answerable and six unsupported queries. Recall@K and MRR use labeled policy citations. Retrieval abstention measures empty result sets. Vector and hybrid top-k return candidates even when none supplies an answer. The live agent demo checks whether the agent can abstain on a missing-evidence question.

Initial synthetic results with `all-minilm`: keyword, vector, and hybrid each returned the labeled source in the top two for all 18 answerable queries. Keyword search returned no passages for five of the six unsupported queries. The local parser got 50% field accuracy across 32 invoices, with four unsafe auto-exports. Treat these as baselines for this fixture set.

### Run the invoice agent over MCP

Start the read-only demo server in one terminal. Set the URL below to the same port.

```sh
.venv/bin/python -m backend.demo_mcp_server --port 9000
```

In another terminal, run a policy exception, supplier lookup, and missing-evidence scenario with an installed model that supports tools.

```sh
INTELLIFLOW_OLLAMA_MODEL=gpt-oss:20b \
INTELLIFLOW_MCP_URL=http://127.0.0.1:9000/mcp \
INTELLIFLOW_MCP_TOOLS=lookup_invoice_policy,lookup_supplier \
.venv/bin/python -m labs.agent_demo
```

To try it in the Builder, configure the same MCP variables on FastAPI, save an agent with `PROMPT` from `labs/agent_demo.py`, and enable both tools. Remove `lookup_supplier` from the API allowlist and reload tool discovery to demonstrate a denied selection. The MCP server listens on localhost and serves fictional data.

### Train and compare adapters

Install the optional lab dependencies alongside the backend requirements in a separate Python environment. Use the same model revision and held-out set for each mode. Supply the model commit SHA with `--revision` to pin a comparison. The lab saves the resolved revision, software versions, seed, metrics, and any adapter. Training masks the prompt tokens. The 4-bit modes use NF4 and double quantization, and require CUDA and `bitsandbytes`. [Hugging Face PEFT quantization guide](https://huggingface.co/docs/peft/developer_guides/quantization)

```sh
python -m pip install -r backend/requirements.txt -r labs/requirements.txt
python -m labs.train_invoice --mode base --output /tmp/invoice-base
python -m labs.train_invoice --mode lora --output /tmp/invoice-lora
python -m pip install bitsandbytes
python -m labs.train_invoice --mode base-4bit --output /tmp/invoice-base-4bit
python -m labs.train_invoice --mode qlora --output /tmp/invoice-qlora
```

Each output directory must be new. Use `--max-steps 1 --limit 1` for a training smoke test. Compare base zero-shot and few-shot metrics with adapter metrics and the recorded CUDA memory peaks. Use more supplier layouts and independently labeled examples before making a rollout decision.
