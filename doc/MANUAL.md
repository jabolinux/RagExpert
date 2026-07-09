# LangChain Agent Builder — RAG-Powered Agent Factory

**Author:** Jaime Alfredo Bonilla Perez — jaimebp@gmail.com

**Version:** 1.0.0 — July 2026

---

## 1. Introduction

### 1.1 What It Is

LangChain Agent Builder is an **OpenAI-compatible RAG proxy** that ingests the complete LangChain OpenTutorial documentation (225+ tutorials) and exposes each LangChain topic as a virtual OpenAI model. Any tool that speaks the OpenAI protocol — opencode, Continue, Cursor, Python, cURL — sees it as just another LLM provider.

### 1.2 Core Concept: One Model = One LangChain Topic

Each ChromaDB collection maps to one model name:

| Model name | Topic | Example question |
|---|---|---|
| `langchain-agents` | 15-Agent | "How to build a ReAct agent?" |
| `langchain-langgraph` | 17-LangGraph | "How to create a state graph?" |
| `langchain-rag` | 12-RAG | "Best retrieval strategy for code docs?" |
| `langchain-chains` | 14-Chains | "How to build a multi-chain pipeline?" |
| `langchain-memory` | 05-Memory | "How to add conversation memory?" |

### 1.3 Use Cases

- Build custom agents by querying LangGraph + Agent tutorials
- Learn LangChain interactively — ask about chains, tools, retrievers
- Train juniors on LangChain patterns through RAG-powered Q&A
- Integrate with opencode/Continue/Cursor for AI-assisted agent development
- Batch-ingest any documentation into topic-specific collections

---

## 2. Architecture

### 2.1 Component Diagram

```
opencode / Continue / Cursor / cURL / Python
  │
  │  GET  /v1/models       → model list
  │  POST /v1/chat/completions → { model, messages, stream }
  │  POST /v1/ingest       → { model, file, title }
  ▼
┌─────────────────────────────────────────────────────────────┐
│                   API Router (FastAPI)                       │
│   GET /v1/models   │  POST /v1/chat/completions  │ /ingest  │
└─────────────────────┼─────────────────────────────┼─────────┘
                      │                             │
┌─────────────────────▼──────────┐   ┌──────────────▼─────────┐
│      RAG Middleware             │   │   Pipeline Ingest      │
│ 1. Extract last user message   │   │ 1. Document Loader     │
│ 2. Query ChromaDB (top-5)      │   │ 2. Text Splitter       │
│ 3. Build context w/ citations  │   │ 3. SHA-256 dedup       │
│ 4. Inject as system prompt     │   │ 4. ChromaDB upsert     │
└─────────────────┬──────────────┘   └────────────────────────┘
                  │
┌─────────────────▼──────────────┐
│         LLM Router              │
│  Ollama │ OpenAI │ Claude │ LM  │
│  Studio │ vLLM                  │
└─────────────────┬──────────────┘
                  ▼
          LLM Backend (external)
```

### 2.2 Deployment Diagram

```
┌──────────────────────────────────────────────────────────────┐
│                    docker-compose.yml                         │
│  ┌─────────────────────┐  ┌──────────────────┐ ┌──────────┐ │
│  │ agent-proxy:8000     │  │ agent-chroma:8001│ │ ollama   │ │
│  │ Python 3.11 + FastAPI│  │ ChromaDB server  │ │ :11434   │ │
│  │ config.yaml → /app   │  │ data/ → /chroma  │ │ ~/.ollama│ │
│  │ data/ → /app/data    │  └──────────────────┘ └──────────┘ │
│  └─────────────────────┘                                      │
└──────────────────────────────────────────────────────────────┘
```

### 2.3 Ingest Flow

POST `/v1/ingest` → Document Loader (by extension) → RecursiveCharacterTextSplitter (1000/200) → SHA-256 hash → dedup filter → ChromaDB upsert → `{ chunks_added: N }`

### 2.4 Query Flow

POST `/v1/chat/completions` → extract user message → top-5 retrieval → build numbered context with source citations → inject system prompt → LLM Router resolves backend → forward enriched prompt → stream/complete response

### 2.5 Architectural Decisions (ADRs)

| ID | Decision | Chosen | Alternatives |
|---|---|---|---|
| ADR-001 | Framework | FastAPI | Express.js, Spring Boot |
| ADR-002 | Vector DB | ChromaDB | Pinecone, Weaviate |
| ADR-003 | API protocol | OpenAI-compatible | Custom, MCP, gRPC |
| ADR-004 | Topic separation | Collections as models | Namespaces, separate DBs |
| ADR-005 | Chunking | RecursiveCharacterTextSplitter (1000/200) | Fixed, semantic |
| ADR-006 | Embedding | all-MiniLM-L6-v2 (Chroma built-in) | OpenAI, Voyage |
| ADR-007 | Reasoning | Delegated to external LLM | Custom Python node |
| ADR-008 | Tool mgmt | Removed (opencode handles tools) | Keep MCP layer |
| ADR-009 | Orchestration | Simple proxy | LangGraph internal flow |

---

## 3. System Requirements

### 3.1 Hardware

| Component | Minimum | Recommended |
|---|---|---|
| CPU | 2 cores | 4+ cores |
| RAM | 4 GB | 8+ GB (16 GB for local LLMs) |
| Disk | 5 GB | 20+ GB (models + vector DB) |
| GPU | Not required | Optional (local LLM inference) |

### 3.2 Software

- Docker Engine 24+ & Docker Compose v2+ (for containerized deployment)
- OR Python 3.11+, pip, virtualenv (for local development)

### 3.3 Ports

| Port | Service | Purpose |
|---|---|---|
| 8000 | Agent Proxy | API endpoint |
| 8001 | ChromaDB | Vector database |
| 11434 | Ollama | Local LLM |
| 1234 | LM Studio | Optional LLM |
| 8000 (host) | vLLM | Optional LLM |

---

## 4. Installation & Deployment

### 4.1 Docker (Recommended)

```bash
cd /home/jaime/proyectos/root/proyectos/RagAgent
export OPENAI_API_KEY="sk-..."          # optional
export ANTHROPIC_API_KEY="sk-ant-..."   # optional
docker compose run ollama ollama pull lfm2:24b
docker compose up -d
curl http://localhost:8000/v1/models    # verify
```

### 4.2 Local Development

```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
chroma run --path /tmp/chroma-data --port 8001 &   # separate terminal
ollama serve &                                      # separate terminal
CHROMA_HOST=localhost CHROMA_PORT=8001 \
  OLLAMA_BASE_URL=http://localhost:11434/v1 \
  uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 4.3 In-Process Mode (No ChromaDB Server)

```bash
CHROMA_IN_PROCESS=true CHROMA_PERSIST_DIR=/tmp/chroma-data \
  OLLAMA_BASE_URL=http://localhost:11434/v1 \
  uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 4.4 Management Script

```bash
./run.sh start              # docker compose up -d
./run.sh stop               # docker compose stop
./run.sh restart            # docker compose restart
./run.sh status             # container status
./run.sh logs               # tail logs
./run.sh clean              # DELETE all data + containers + volumes
./run.sh clean-data         # delete only vector DB
./run.sh pull-model <name>  # pull Ollama model (default: lfm2:24b)
./run.sh shell              # bash inside proxy container
```

### 4.5 Post-Installation Verification

```bash
curl -s http://localhost:8000/v1/models                    # → 200 + model list
curl -X POST http://localhost:8000/v1/ingest \
  -F "model=langchain-agents" \
  -F "file=@data/docs/15-Agent/01-Agent.ipynb"             # → chunks_added > 0
```

---

## 5. Configuration

### 5.1 `config.yaml`

```yaml
llm_backends:
  default: ollama
  collection_backends:
    langchain-agents: ollama
    langchain-langgraph: ollama
  backends:
    ollama:
      type: openai-compatible
      base_url: ${OLLAMA_BASE_URL:-http://ollama:11434/v1}
      api_key: ollama
      default_model: lfm2:24b
      models: [llama3, mistral, qwen2.5, lfm2:24b]
    openai:
      type: openai
      api_key: ${OPENAI_API_KEY}
      models: [gpt-4o, gpt-4o-mini, gpt-4-turbo]
    claude:
      type: anthropic
      api_key: ${ANTHROPIC_API_KEY}
      models: [claude-3-opus, claude-3-sonnet, claude-3-haiku]
    lmstudio:
      type: openai-compatible
      base_url: ${LMSTUDIO_BASE_URL:-http://host.docker.internal:1234/v1}
      api_key: not-needed
      default_model: local-model
    vllm:
      type: openai-compatible
      base_url: ${VLLM_BASE_URL:-http://host.docker.internal:8000/v1}
      api_key: not-needed
      default_model: mistralai/Mistral-7B-v0.1
embedding:
  provider: chroma
  model: all-MiniLM-L6-v2
chroma:
  host: ${CHROMA_HOST:-chroma}
  port: ${CHROMA_PORT:-8001}
  persist_directory: /app/data/chroma
ingest:
  chunk_size: 1000
  chunk_overlap: 200
  default_collection: default
```

### 5.2 Environment Variables

| Variable | Default | Description |
|---|---|---|
| `CHROMA_HOST` | `chroma` | ChromaDB hostname |
| `CHROMA_PORT` | `8001` | ChromaDB port |
| `CHROMA_IN_PROCESS` | (empty) | `true` for embedded Chroma |
| `CHROMA_PERSIST_DIR` | from config | Persist path for in-process |
| `OLLAMA_BASE_URL` | `http://ollama:11434/v1` | Ollama endpoint |
| `LMSTUDIO_BASE_URL` | `http://host.docker.internal:1234/v1` | LM Studio endpoint |
| `VLLM_BASE_URL` | `http://host.docker.internal:8000/v1` | vLLM endpoint |
| `OPENAI_API_KEY` | (empty) | OpenAI key |
| `ANTHROPIC_API_KEY` | (empty) | Claude key |

### 5.3 Model → LLM Mapping

Resolution order: (1) exact match in a backend's `models` list → that backend, (2) match in `collection_backends` → mapped backend with its `default_model`, (3) fallback → `default` backend with its `default_model`.

### 5.4 Docker Host Access

Use `host.docker.internal` to reach host services. Docker Compose v2 resolves this automatically on Linux.

---

## 6. API Reference

### 6.1 `GET /v1/models`

Lists ChromaDB collections as OpenAI models. Returns `["default"]` if empty.

```json
{"object":"list","data":[{"id":"langchain-agents","object":"model","created":1700000000,"owned_by":"langchain-agent-builder"}]}
```

### 6.2 `POST /v1/chat/completions`

Chat with RAG. Supports SSE streaming.

**Request:** `{"model":"langchain-agents","messages":[{"role":"system","content":"You are a LangChain expert assistant."},{"role":"user","content":"How to build a tool-calling agent?"}],"stream":false,"temperature":0.7}`

**Non-streaming response:** `{"id":"chatcmpl-139","object":"chat.completion","model":"lfm2:24b","choices":[{"index":0,"message":{"role":"assistant","content":"To build a tool-calling agent..."},"finish_reason":"stop"}]}`

**Streaming (SSE):**
```
data: {"id":"chatcmpl-467","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"role":"assistant","content":"To"},"finish_reason":null}]}
data: {"id":"chatcmpl-467","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"content":" build"},"finish_reason":null}]}
data: [DONE]
```

### 6.3 `POST /v1/ingest`

Upload a document (multipart/form-data). Fields: `model`, `file`, `title` (optional).

**Response:** `{"status":"ok","collection":"langchain-agents","chunks_added":42,"document":"01-Agent.ipynb"}`

**Supported formats:** `.pdf`, `.docx`, `.txt`, `.md`, `.html`, `.csv`

### 6.4 Errors

```json
{"error":{"message":"...","type":"bad_request|not_found_error|internal_error","param":null,"code":null}}
```
HTTP codes: 400 (bad request), 404 (not found), 500 (internal error).

---

## 7. User Manual

### 7.1 Ingest LangChain Tutorials

```bash
curl -X POST http://localhost:8000/v1/ingest -F "model=langchain-agents" -F "file=@data/docs/15-Agent/01-Agent.ipynb"
curl -X POST http://localhost:8000/v1/ingest -F "model=langchain-langgraph" -F "file=@data/docs/17-LangGraph/01-Core-Features/01-Graph/Graph.md"
curl -X POST http://localhost:8000/v1/ingest -F "model=langchain-rag" -F "file=@data/docs/12-RAG/01-RAG.ipynb"
```

Duplicate chunks are auto-skipped via SHA-256 hash dedup.

### 7.2 Query from opencode / Continue / Cursor

**opencode** (`~/.opencode/custom_config.json`): `{"provider":"openai","apiBase":"http://localhost:8000/v1","model":"langchain-agents"}`

**Continue** (`~/.continue/config.json`): `{"models":[{"title":"LangChain Agents","provider":"openai","apiBase":"http://localhost:8000/v1","model":"langchain-agents"}]}`

**Cursor:** Settings → Models → Add custom OpenAI-compatible: `http://localhost:8000/v1`, model `langchain-langgraph`.

### 7.3 Query from cURL

```bash
curl http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"langchain-agents","messages":[{"role":"system","content":"You are a LangChain expert."},{"role":"user","content":"How to build a ReAct agent?"}],"stream":false}'
```

### 7.4 Query from Python

```python
import httpx
c = httpx.Client(base_url="http://localhost:8000/v1")
resp = c.post("/chat/completions", json={"model":"langchain-agents","messages":[{"role":"user","content":"How to build a ReAct agent?"}],"stream":False})
print(resp.json()["choices"][0]["message"]["content"])
```

### 7.5 Complete Workflow Example

```bash
curl -X POST http://localhost:8000/v1/ingest -F "model=langchain-langgraph" -F "file=@data/docs/17-LangGraph/03-Use-Cases/01-MCP/MCP.md"
curl http://localhost:8000/v1/models
curl http://localhost:8000/v1/chat/completions -H "Content-Type: application/json" \
  -d '{"model":"langchain-langgraph","messages":[{"role":"user","content":"How to create an MCP agent with LangGraph?"}],"stream":false}'
```

---

## 8. Technical Manual

### 8.1 Project Structure

```
RagAgent/
├── app/
│   ├── __init__.py          # Package marker
│   ├── main.py              # FastAPI routes + entry point
│   ├── models.py            # Pydantic contracts
│   ├── config_loader.py     # YAML + env var resolution
│   ├── chroma_client.py     # ChromaDB singleton (HTTP / in-process)
│   ├── rag_middleware.py    # Retrieval + context injection
│   ├── llm_router.py        # Backend dispatch + streaming
│   └── pipeline_ingest.py   # Load → split → hash → upsert
├── config.yaml              # Central config
├── Dockerfile               # Container build
├── docker-compose.yml       # 3-service orchestration
├── requirements.txt         # Dependencies
├── run.sh                   # Service management
├── run_test.sh / test_proxy.py  # Tests
├── data/docs/               # 225+ LangChain tutorials
├── data/chroma/             # Vector DB (gitignored)
├── doc/                     # English docs
└── doc_es/                  # Spanish docs
```

### 8.2 Component Descriptions

- **`app/main.py`** — FastAPI with 3 routes: `GET /v1/models` (list collections), `POST /v1/chat/completions` (RAG + LLM dispatch, streaming or complete), `POST /v1/ingest` (file upload → ingest → cleanup).
- **`app/models.py`** — Pydantic models: `ChatMessage`, `ChatRequest`, `ModelInfo`, `ModelList`, `IngestResponse`.
- **`app/config_loader.py`** — Singleton. Parses `config.yaml`, resolves `${VAR:-default}` patterns. Key method: `get_backend_for_model()` three-tier lookup.
- **`app/chroma_client.py`** — Lazy singleton. HTTP mode (`chromadb.HttpClient`) or in-process (`PersistentClient` when `CHROMA_IN_PROCESS=true`).
- **`app/rag_middleware.py`** — `retrieve()` (top-5 ChromaDB query), `build_context()` (numbered chunks with source), `inject_context_into_messages()` (enrich messages with RAG system prompt).
- **`app/llm_router.py`** — `LLMRouter` class. Supports `openai-compatible`, `openai`, `anthropic` backends. Maps user model → backend model. Proxies SSE streaming via `httpx.AsyncClient`.
- **`app/pipeline_ingest.py`** — Five stages: loader by extension → RecursiveCharacterTextSplitter → SHA-256 hash → dedup → batch upsert with metadata.

### 8.3 Init Flow

`uvicorn` imports `app.main` → `config_loader` parses YAML → `chroma_client` lazy-init on first call → `llm_router` singleton → FastAPI listens on :8000.

### 8.4 Streaming

`stream=true` → `StreamingResponse(media_type="text/event-stream")` → async generator forwards SSE `data:` lines from `httpx.AsyncClient(timeout=120)` POST to backend until `[DONE]`.

### 8.5 Dedup

Each chunk SHA-256 hashed. `_existing_hashes()` loads all collection metadata hashes. Duplicates skipped. Allows safe re-ingestion.

### 8.6 Error Handling

Pydantic boundary validation. Unsupported formats → 400. LLM backend timeouts/errors → 500. Temp files cleaned via `try/finally`.

### 8.7 Docker

`Dockerfile`: `python:3.11-slim` + requirements + app code. `docker-compose.yml`: 3 services — `proxy` (built), `chroma` (chromadb/chroma), `ollama` (ollama/ollama). Bind mounts for config, data, models.

### 8.8 Tests

`test_proxy.py` — Python E2E: models → ingest → query. `run_test.sh` — bash runner: starts ChromaDB + uvicorn, runs requests, cleans up.

### 8.9 Security

API keys from env only. Config with safe fallbacks. Temp files deleted. No auth on proxy (local/trusted network).

---

## 9. Troubleshooting

### Proxy won't start

- `No module named 'app'` → run from project root
- `requires "python-multipart"` → `pip install python-multipart`

### ChromaDB connection error

- `invalid literal for int(): '${CHROMA_PORT}'` → use current `config_loader.py` (resolves env vars)
- `MaxRetryError: Host: chroma Port: 8001` → `docker compose ps`, check logs

### Ingest errors

- `Unsupported format: .xyz` → convert to pdf/docx/txt/md/html/csv
- `FileNotFoundError` → use mounted volumes (`./data/`, `./documentos/`)
- `chunks_added: 0` → all chunks are duplicates; use a different collection name

### Query errors

- Model not found → add `default_model` or `collection_backends` entry
- Empty/irrelevant answers → check model matches collection, verify ingest succeeded

### Docker issues

- Port conflict → change host port in `docker-compose.yml`
- Ollama exits → out of memory; use a smaller model (`llama3.2:1b`)
- Cannot reach `host.docker.internal` → add `extra_hosts: ["host.docker.internal:host-gateway"]`

### Performance

Slow responses: use a smaller LLM, switch to cloud API backend, or enable `CHROMA_IN_PROCESS=true`.

---

## 10. File Reference

| File | Description |
|---|---|---|
| `app/__init__.py` | Package marker |
| `app/main.py` | FastAPI app (3 endpoints) |
| `app/models.py` | Pydantic models |
| `app/config_loader.py` | YAML + env var resolution |
| `app/chroma_client.py` | ChromaDB singleton |
| `app/rag_middleware.py` | RAG retrieval + context |
| `app/llm_router.py` | LLM dispatcher + streaming |
| `app/pipeline_ingest.py` | Ingest: load → split → dedup → upsert |
| `config.yaml` | Central configuration |
| `Dockerfile` | Container build (python:3.11-slim) |
| `docker-compose.yml` | 3-service orchestration |
| `requirements.txt` | Python dependencies |
| `run.sh` | Service management script |
| `run_test.sh` | Integration test runner |
| `test_proxy.py` | E2E test script |
| `README.md` | Project README |
| `doc/MANUAL.md` | This file |
| `doc/ARCHITECTURE.md` | Architecture document |
| `doc/REQUIREMENTS.md` | System requirements |
| `data/docs/` | 225+ LangChain tutorial files |
| `data/chroma/` | ChromaDB persistence (runtime) |
| `documentos/` | Volume for ingest uploads |

---

**Author:** Jaime Alfredo Bonilla Perez — jaimebp@gmail.com

*Generated — July 2026*
