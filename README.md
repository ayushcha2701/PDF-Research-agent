# PDF Research Copilot

[![tests](https://github.com/ayushcha2701/PDF-Research-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/ayushcha2701/PDF-Research-agent/actions/workflows/tests.yml)

Ask questions about your PDFs and get answers with page citations. An LLM agent decides when to search, calls a search tool over MCP, and answers only from what it found.

Built as a hands-on project to learn the parts of a production LLM application: retrieval, tool use, evaluation, an API and tracing. It is a working prototype, not a production system (see [Known limits](#known-limits)).

## How it works

```
                    ┌─────────────────────────────────────────────┐
 user ── HTTP ───►  │ FastAPI  /login, /chat (one agent per user) │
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
                         │ top 20 re-scored by │
                         │ a cross-encoder     │
                         └─────────────────────┘

 Every question is traced in Langfuse (agent run, each LLM call, each tool call).
```

- **Retrieval:** PDFs are split into 120-word chunks (30-word overlap). Each chunk is embedded locally with `nomic-embed-text` (Ollama) and stored in Qdrant. Search combines vector search and BM25 keyword search with Reciprocal Rank Fusion, then a small cross-encoder reranker (`Xenova/ms-marco-MiniLM-L-6-v2`, run locally with `fastembed`) re-scores the top 20 and keeps the best 5.
- **Agent:** the model gets one tool, `search_documents`, and decides whether and how often to call it. The loop stops after `MAX_AGENT_STEPS`. Conversation history (last 10 turns) is kept per user.
- **MCP:** the search tool runs as a separate MCP server process; the agent talks to it through an MCP client.
- **Answers:** the system prompt requires citations in the form `[file.pdf, p. 7]` and an explicit "couldn't find enough evidence" reply when the excerpts don't answer the question.
- **Citation check:** code (not the model) compares every citation in an answer with the passages the search tool actually returned. The API reports any other citation in `unsupported_citations`, and the UI shows a warning.
- **Async chat call:** the chat model is called with an async client, so one slow model response does not block other requests.
- **Authentication:** users sign up and log in (`POST /register`, `POST /login`). Passwords are stored only as argon2 hashes in a small SQLite file (`app/data/user.db`). Login returns a signed JWT (60 minutes), and `/chat` requires it. The username inside the token is the user id, so every user gets their own agent, conversation memory and Langfuse traces.

## Setup

Requirements: Python 3.12+, [uv](https://docs.astral.sh/uv/), [Ollama](https://ollama.com), an API key for an OpenAI-compatible chat endpoint (tested with Gemini), and a free [Langfuse](https://langfuse.com) project.

```bash
uv sync
ollama pull nomic-embed-text
```

The reranker model (about 80 MB) downloads the first time a search runs. Set `RERANK_CANDIDATES=0` to turn reranking off, or `RERANK_MODEL` to use another model supported by `fastembed`.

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
| `JWT_SECRET` | key that signs login tokens; make one with `uv run python -c "import secrets; print(secrets.token_hex(32))"` and keep it secret (in production, load it from a secret manager) | |

The first start embeds every chunk (a few minutes on a laptop) and saves `app/data/index.json` and a local Qdrant folder `app/data/qdrant`. **If you change the chunker settings or add, remove or replace a PDF, delete those two (not the whole `app/data` folder, which also holds `user.db` with your users) and restart**, or the old index is reused. To keep several document sets apart, point `DOCUMENTS_DIR` and `DATA_DIR` (optional settings, default `app/documents` and `app/data`; `RERANK_MODEL` and `RERANK_CANDIDATES` are optional too) at other folders.

## Run

```bash
# terminal chat
uv run python -m app.main

# HTTP API, then open http://127.0.0.1:8000/docs
uv run uvicorn app.api:app
```

`/chat` needs a login token. Create a user, log in, and send the token:

```bash
curl -X POST http://127.0.0.1:8000/register \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "password": "a-long-password"}'

curl -X POST http://127.0.0.1:8000/login \
  -d "username=alice&password=a-long-password"
# -> {"access_token": "<token>", "token_type": "bearer"}

curl -X POST http://127.0.0.1:8000/chat \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"message": "What does the document say about evaluation?"}'
```

On the `/docs` page, the **Authorize** button does the login for you.

Only one process can open the local Qdrant folder at a time, so don't run the API, the terminal chat and the evals together.

### Chat UI

A small Streamlit chat screen that sends each question to the API. Start the API first (above, or the Docker container), then in a second terminal:

```bash
uv run streamlit run ui.py
```

![Chat UI answering a question with a page citation](docs/ui.png)

The page opens on **Log in** and **Sign up** tabs and shows the chat only after a successful login (**Log out** is in the sidebar). If the token expires, the next question shows "Your session expired" and the login screen returns. The UI shows a readable error if the API is not running or returns an error. The conversation history is kept by the API, not by the browser.

### Docker

The image contains the code, its dependencies and the reranker model (so containers need no internet to start). Secrets, PDFs and the saved index are mounted when the container starts, so nothing private is baked in (`.dockerignore` excludes `.env`, `app/data`, `app/documents` and the public eval folders).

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

Two evals live in `app/eval/`, and each runs on two document sets:

| Set | Document | Questions | Reproducible? |
|---|---|---|---|
| Public | [NIST AI Risk Management Framework 1.0](https://doi.org/10.6028/NIST.AI.100-1) (48 pages) | `public_questions.json`: 45 answerable, 5 not in the document | Yes, see below |
| Private | the author's own chat export | `questions.json`: 45 answerable, 5 not in the document | No, the PDF is not included |

All questions were written from the document text, and every page number was checked against the extracted text. That can favour keyword matching, and 45 questions is small: a difference of one or two questions is noise.

To reproduce the public numbers (PowerShell: use `$env:DOCUMENTS_DIR = "..."` instead of the inline variables):

```bash
mkdir -p app/eval/public_docs
curl -L -o app/eval/public_docs/NIST.AI.100-1.pdf https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf

DOCUMENTS_DIR=app/eval/public_docs DATA_DIR=app/eval/public_data \
  uv run python -m app.eval.run_eval app/eval/public_questions.json
```

### Search eval

`uv run python -m app.eval.run_eval [questions.json]`: each question has its correct page(s). A hit means a correct page is among the top 5 results. MRR is the average of 1 / rank of the first correct result. The last row is the search the agent actually uses.

**Public set (NIST, 187 chunks):**

| Method | Correct page first | In top 5 | MRR |
|---|---|---|---|
| embeddings | 33/45 | 40/45 | 0.80 |
| BM25 | 30/45 | 40/45 | 0.76 |
| hybrid | 37/45 | 43/45 | 0.87 |
| **hybrid + rerank** | **42/45** | **45/45** | **0.96** |

**Is hybrid worth it?** I split the public questions into 18 exact-term questions (IDs such as `GOVERN 1.7`, an e-mail address, a law number, standard numbers) and 27 questions about meaning, and measured MRR for each:

| Questions | embeddings | BM25 | hybrid |
|---|---|---|---|
| 18 exact-term | 0.58 | 0.63 | **0.81** |
| 27 meaning | **0.94** | 0.85 | 0.91 |

Hybrid wins clearly on exact terms and loses a little on meaning, so I kept it. On the private set hybrid was no better than embeddings alone (see below), which is why I tested again on a second document.

**Reranking.** Retrieving 20 hybrid results and re-scoring them with a cross-encoder improved both sets (the model reads the question and each chunk together, so it can tell apart chunks that merely look similar). Retrieving 10, 20 or 30 candidates gave about the same result, so I kept 20.

**Private set (120-word chunks):**

| Method | Correct page first | In top 5 | MRR |
|---|---|---|---|
| embeddings | 23/45 | 36/45 | 0.61 |
| BM25 | 15/45 | 25/45 | 0.42 |
| hybrid | 23/45 | 33/45 | 0.60 |
| **hybrid + rerank** | **26/45** | **37/45** | **0.67** |

**Chunk size** (private set, before reranking) was tuned first:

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

Smaller chunks rank vector search better but hurt keyword search. Eight private questions are still missed after reranking; for example, a one-word fact inside a long list of tools is never matched, because the chunk's meaning is "a list of tools".

### Answer eval

`uv run python -m app.eval.answer_eval [questions.json]`: runs the full agent (a fresh agent for each question, so no history leaks between questions) and scores each answer.

- **correct:** an LLM judge checks that the answer states the expected fact.
- **faithful:** an LLM judge checks that the answer is supported by the retrieved text.
- **refused:** for questions that are not in the document, the answer must say there is not enough evidence.
- **cited / cite ok:** checked in code, not by the judge: the answer contains a citation, and every cited page was really returned by the search.
- **failed:** questions where the agent or judge crashed. They are reported, not dropped from the count.

Results (50 questions per document: 45 answerable, 5 not in the document; a fresh agent for each question, reranking on):

| Document | correct | faithful | refused | has citation | cite ok | failed |
|---|---|---|---|---|---|---|
| Public: NIST AI RMF 1.0 | 45/45 | 45/45 | 4/5 | 44/45 | 45/45 | 0/50 |
| Private: my project notes | 38/43 | 43/43 | 5/5 | 37/43 | 43/43 | 2/50 |

How to read this:

- **Public refusal 4/5:** the fifth answer was "I couldn't find any information...", which is a real refusal, but the script only counts the phrase "find enough evidence". By reading it is 5/5.
- **Private 38/43:** the scored answers are the 43 that finished. The 5 misses are mostly answers where the agent said it could not find a fact that is in the document. This matches the search misses above, where the fact sits inside a long list chunk.
- **Private failed 2/50:** one question ran out of agent steps, and one got a 503 (Service Unavailable) from the Gemini API. They are reported, not hidden.
- **Caveats:** the judge is the same model family as the answerer. "I don't know" counts as faithful, so faithful must be read together with correct. NIST AI RMF is a well-known document, so the model may partly know it; the private set is the harder test. An older run (11/15 correct on 200-word chunks, before memory) is superseded by these numbers.

## Tests

```bash
uv run pytest
```

82 unit tests covering the chunker, cosine similarity, BM25, the citation check, the reranking step, the LLM client's error handling and async behaviour, the agent loop (tool calls, broken tool arguments, step limit, conversation memory), and authentication (password hashing, tokens, the user table, and the register, login and locked-chat endpoints). They use a fake LLM, a fake MCP client and a fake reranker, so they need no network, API key or `.env` file (`tests/conftest.py` sets dummy settings), and they don't send traces to Langfuse. GitHub Actions runs them on every push to `main` and on pull requests.

## Project layout

```
app/
  api.py            FastAPI app (POST /register, POST /login, POST /chat, GET /health)
  main.py           terminal chat
  agents/           ResearchAgent: tool-calling loop and chat history
  core/             settings (pydantic-settings), the LLM client wrapper, the citation check, password hashing and tokens (security.py), the user table (user.py)
  mcp_server/       MCP server exposing search_documents
  mcp_client/       MCP client used by the agent
  rag/              loader, chunker, BM25, cosine, Qdrant store, hybrid search and reranking
  prompts/          system prompt
  eval/             search eval, answer eval, question sets (private and public)
tests/              unit tests
.github/workflows/   CI: runs the tests
ui.py               Streamlit chat screen (calls the API)
docs/               screenshots used in this README
```

## Known limits

- **Basic authentication only.** Anyone who can reach the API can create an account (no email check, no admin approval). There is no password reset, no refresh token or logout on the server (a token works until it expires after 60 minutes), and no rate limiting on login. The signing secret comes from `.env`; production would load it from a secret manager and could use an identity provider instead of storing passwords.
- **Users share the documents.** Login controls who can ask questions, but every user searches the same PDFs. Per-user documents would need upload and a separate index per user.
- **Logout only clears the page.** The server keeps a user's conversation memory until it restarts, so after logging back in the screen is empty but the agent still remembers.
- **Memory is in-process.** History is lost when the server restarts and is not shared between workers. Users are stored in a single SQLite file, which suits one server and a few users.
- **One search at a time.** The chat call is async, but search (embedding the question, the reranker) runs synchronously inside a single MCP server process, so concurrent users queue for it.
- **Documents are loaded once at startup.** There is no upload endpoint, and text-only PDFs are supported (no OCR).
- **Small evaluation.** About 45 questions per document, written by the author from the document text (which can favour keyword matching), on two documents. The LLM judge in the answer eval is the same model family as the agent.
- **Prompt rules are not a security boundary.** The prompt tells the model to treat document text as untrusted, but there is no separate defence against prompt injection or access control on documents.

## Possible next steps

Per-user documents, PDF upload, password reset and login rate limiting, an async search path, and a larger evaluation set with questions written by people who haven't read the document.

Not done on purpose: a Docker Compose file that also runs the embedding model, and pushing the image to a registry.
