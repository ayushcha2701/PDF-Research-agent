# PDF Research Copilot

Ask questions about your PDFs and get answers with page citations. An LLM agent decides when to search, calls a search tool over MCP, and answers only from what it found.

Built as a hands-on project to learn the parts of a production LLM application: retrieval, tool use, evaluation, an API and tracing. It is a working prototype, not a production system (see [Known limits](#known-limits)).

## How it works

```
                    ┌─────────────────────────────────────────────┐
 user ── HTTP ───►  │ FastAPI  POST /chat   (one agent per user)  │
 or terminal        └───────────────┬─────────────────────────────┘
                                    ▼
                         ┌─────────────────────┐        ┌────────────┐
                         │ ResearchAgent       │ ─────► │ Gemini     │  chat + tool calls
                         │ (loop, max 5 steps, │        │ (OpenAI-   │
                         │  keeps chat history)│ ◄───── │ compatible)│
                         └──────────┬──────────┘        └────────────┘
                                    │ tool call: search_documents(query)
                                    ▼  MCP over stdio
                         ┌─────────────────────┐
                         │ MCP server          │
                         │ hybrid search       │
                         │  ├ semantic: Qdrant (vectors from Ollama)
                         │  └ keyword: BM25 (hand-written)
                         │ merged with RRF     │
                         └─────────────────────┘

 Every question is traced in Langfuse (agent run, each LLM call, each tool call).
```

- **Retrieval:** PDFs are split into 120-word chunks (30-word overlap). Each chunk is embedded locally with `nomic-embed-text` (Ollama) and stored in Qdrant. Search combines vector search and BM25 keyword search with Reciprocal Rank Fusion.
- **Agent:** the model gets one tool, `search_documents`, and decides whether and how often to call it. The loop stops after `MAX_AGENT_STEPS`. Conversation history (last 10 turns) is kept per user.
- **MCP:** the search tool runs as a separate MCP server process; the agent talks to it through an MCP client.
- **Answers:** the system prompt requires citations in the form `[file.pdf, p. 7]` and an explicit "couldn't find enough evidence" reply when the excerpts don't answer the question.

## Setup

Requirements: Python 3.12+, [uv](https://docs.astral.sh/uv/), [Ollama](https://ollama.com), an API key for an OpenAI-compatible chat endpoint (tested with Gemini), and a free [Langfuse](https://langfuse.com) project.

```bash
uv sync
ollama pull nomic-embed-text
```

Put your PDFs in `app/documents/` (this folder is git-ignored). Create a `.env` file in the project root:

| Variable | Meaning | Example |
|---|---|---|
| `APP_NAME`, `ENVIRONMENT` | labels | `pdf-research-copilot`, `dev` |
| `LLM_PROVIDER` | label for the chat provider | `gemini` |
| `LLM_MODEL` | chat model | `gemini-3.1-flash-lite` |
| `LLM_BASE_URL` | OpenAI-compatible base URL of the chat model | Gemini's OpenAI-compatible URL |
| `API_KEY` | key for the chat endpoint | |
| `LLM_TEMPERATURE`, `LLM_TIMEOUT` | sampling temperature, request timeout in seconds | `0.1`, `60` |
| `MAX_AGENT_STEPS` | tool-call rounds before the agent gives up | `5` |
| `EMBEDDING_BASE_URL` | Ollama's OpenAI-compatible URL | `http://127.0.0.1:11434/v1` |
| `EMBEDDING_MODEL` | embedding model | `nomic-embed-text` |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL` | tracing (all three are currently required) | |

The first start embeds every chunk (a few minutes on a laptop) and saves `app/data/index.json` and a local Qdrant folder `app/data/qdrant`. **If you change the chunker settings, delete both and restart**, or the old index is reused.

## Run

```bash
# terminal chat
uv run python -m app.main

# HTTP API, then open http://127.0.0.1:8000/docs
uv run uvicorn app.api:app
```

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What does the document say about evaluation?"}'
```

Only one process can open the local Qdrant folder at a time, so don't run the API, the terminal chat and the evals together.

### Docker

The image contains only the code and its dependencies. Secrets, PDFs and the saved index are mounted when the container starts, so nothing private is baked in (`.dockerignore` excludes `.env`, `app/data` and `app/documents`).

```bash
docker build -t pdf-research-copilot .

# run from the project root (PowerShell shown; use $(pwd) in bash)
docker run --rm -p 8000:8000 \
  -v "$PWD/.env:/code/.env:ro" \
  -v "$PWD/app/documents:/code/app/documents" \
  -v "$PWD/app/data:/code/app/data" \
  -e EMBEDDING_BASE_URL=http://host.docker.internal:<ollama-port>/v1 \
  pdf-research-copilot
```

On PowerShell, put the whole `docker run` command on one line (no `\`). Then open `http://127.0.0.1:8000/docs`.

Two things to know when Ollama runs on the host machine:

- **Address.** Inside a container, `127.0.0.1` is the container itself, so `EMBEDDING_BASE_URL` must point at `host.docker.internal` and Ollama's real port (`11434` by default).
- **Ollama must accept connections from outside `127.0.0.1`.** Set `OLLAMA_HOST=0.0.0.0:<port>` and restart Ollama. This exposes Ollama to your local network, so only do it on a network you trust, and set it back afterwards. In a real deployment the embedding model would be a hosted service or its own container instead.

The `-e` value overrides the one in the mounted `.env`. The MCP search server runs as a child process, and the MCP client passes it a copy of the environment (`env=dict(os.environ)` in `app/mcp_client/client.py`); without that, the child would ignore the override and fall back to `127.0.0.1`.

## Evaluation

Two evals live in `app/eval/`. The questions (`questions.json`) were written from one specific PDF, which is not included in this repository, so the numbers below can only be reproduced with that document. They show how the system was measured, not how it generalises.

**Search eval** (`uv run python -m app.eval.run_eval`): 45 questions, each with the correct page(s). A hit means a correct page is among the top 5 results. MRR is the average of 1 / rank of the first correct result.

| Chunking | Method | Correct page first | In top 5 | MRR |
|---|---|---|---|---|
| 200 words / 50 overlap | embeddings | 15/45 | 35/45 | 0.50 |
| | BM25 | 20/45 | 28/45 | 0.51 |
| | hybrid | 20/45 | 35/45 | 0.58 |
| 80 / 20 | embeddings | 23/45 | 32/45 | 0.59 |
| | BM25 | 15/45 | 26/45 | 0.42 |
| | hybrid | 22/45 | 33/45 | 0.59 |
| **120 / 30 (used)** | embeddings | 23/45 | 36/45 | 0.61 |
| | BM25 | 15/45 | 25/45 | 0.42 |
| | hybrid | 23/45 | 33/45 | 0.60 |

What this shows: smaller chunks rank vector search better but hurt keyword search, and with 120-word chunks hybrid search is no better than vector search alone. On 45 questions, a difference of one or two is within noise. Ten to twelve questions are missed by hybrid search in every setting; for example, a one-word fact inside a long list of tools is never matched, because the chunk's meaning is "a list of tools".

**Answer eval** (`uv run python -m app.eval.answer_eval`): runs the full agent and uses an LLM judge to score whether the answer states the expected fact (correct), whether it is supported by the retrieved text (faithful), and whether unanswerable questions are refused. First 17 questions, measured with 200-word chunks (not re-run since the chunk change): **11/15 correct, 15/15 faithful, 2/2 refused**. Caveats: the judge is the same model family as the agent, and a reply of "I don't know" always counts as faithful.

## Tests

```bash
uv run pytest
```

29 unit tests covering the chunker, cosine similarity, BM25 and the agent loop (tool calls, broken tool arguments, step limit, conversation memory). The agent tests use a fake LLM and a fake MCP client, so they need no network or API key and don't send traces to Langfuse.

## Project layout

```
app/
  api.py            FastAPI app (POST /chat, GET /health)
  main.py           terminal chat
  agents/           ResearchAgent: tool-calling loop and chat history
  core/             settings (pydantic-settings) and the LLM client wrapper
  mcp_server/       MCP server exposing search_documents
  mcp_client/       MCP client used by the agent
  rag/              loader, chunker, BM25, cosine, Qdrant store, hybrid retriever
  prompts/          system prompt
  eval/             search eval, answer eval, questions
tests/              unit tests
```

## Known limits

- **No authentication.** Every request is treated as one user (`demo`), so all callers share one conversation. Production would validate tokens from an identity provider and key each history by the token's user id.
- **Memory is in-process.** History is lost when the server restarts and is not shared between workers.
- **One blocking LLM call at a time.** The chat client is synchronous, so a slow model response blocks other requests. An async client would fix this.
- **Documents are loaded once at startup.** There is no upload endpoint, and text-only PDFs are supported (no OCR).
- **Small evaluation.** 45 questions written by the author from one document; the answer eval was last run on 17 of them.
- **Prompt rules are not a security boundary.** The prompt tells the model to treat document text as untrusted, but there is no separate defence against prompt injection or access control on documents.

## Possible next steps

Authentication and per-user documents, PDF upload, an async client, a larger and more varied evaluation set (including a second document), re-running the answer eval at the current chunk size, and a CI workflow for the tests.

Not done on purpose: a Docker Compose file that also runs the embedding model, and pushing the image to a registry.
