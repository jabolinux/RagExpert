# LangChain Agent Builder — Architecture Document

**Author:** Jaime Alfredo Bonilla Perez — jaimebp@gmail.com

> **Version:** 1.0.0 — July 2026
> **Project:** OpenAI-Compatible RAG Proxy for LangChain OpenTutorial knowledge base

---

## 1. Architectural Vision

This system exposes a **multi-topic LangChain knowledge base as an OpenAI-compatible API**. Any tool that speaks the OpenAI protocol (opencode, continue.dev, Cursor, custom scripts) sees it as just another LLM provider. The system automatically injects RAG context based on the selected model/collection and forwards the enriched prompt to a configurable LLM backend.

### 1.1 Core Concept: One Model = One LangChain Topic

Each ChromaDB collection maps to one "model" in the OpenAI API. Every collection holds chunks from a specific LangChain OpenTutorial topic:

| Model Name | LangChain Topic | Example Question |
|---|---|---|
| `langchain-agents` | 15-Agent | "How to build a ReAct agent with tool calling?" |
| `langchain-langgraph` | 17-LangGraph | "How to create a state graph with conditional edges?" |
| `langchain-rag` | 12-RAG | "What is the best retrieval strategy for code documentation?" |
| `langchain-chains` | 14-Chains | "How to build a multi-chain pipeline with LCEL?" |
| `langchain-memory` | 05-Memory | "How to add conversation memory to an agent?" |
| `langchain-tools` | 06-Tools | "How to define custom tools with structured schemas?" |

### 1.2 Strategic Drivers & Principles

- **Continuous Learning Need**: An agent must ingest technical documentation, extract structured knowledge, and store it persistently to reason over it.
- **Knowledge as Persistent Asset**: Extracted knowledge must be persistent, versioned, traceable, and deduplicated.
- **Topic Separation**: Each domain is an independent ChromaDB collection exposed as a different OpenAI model.
- **LLM Agnosticism**: The system supports Ollama, OpenAI, Claude, LM Studio, vLLM, and any OpenAI-compatible API.
- **OpenAI Protocol Compatibility**: Any OpenAI client library or tool works without modification.

---

## 2. Layer Map

| Layer | Description | Components |
|---|---|---|
| **Strategic Drivers** | Business goals motivating the system | Need for LangChain expertise, multi-topic knowledge, offline capability |
| **Application** | Software components implementing the logic | API Router, RAG Middleware, LLM Router, Pipeline Ingest |
| **Technology** | Infrastructure hosting the application | ChromaDB, LLM Backends, Docker, all-MiniLM-L6-v2 embeddings |
| **Implementation Phases** | Evolution roadmap | Phase 1 (Prototype) → Phase 2 (Multi-Collection) → Phase 3 (Production) |

---

## 3. Business Processes

| Process | Description | Input → Output |
|---|---|---|
| **Ingest** | Load LangChain tutorials → extract text → split into chunks → embed → store | Raw `.md`/`.ipynb` → Knowledge chunks in vector collection |
| **Query** | User question → retrieve chunks → inject as context → forward to LLM → return answer | Question + model → Grounded answer with source citations |
| **Manage** | List collections, monitor ingest status, view stats | Admin commands → Collection inventory |
| **Evaluate** | Verify grounding, detect hallucinations, log for review | Query-response pairs → Quality metrics |

**Quality Contract**: Every response must be grounded in at least one retrieved chunk. If insufficient information exists, the LLM must state it explicitly.

---

## 4. Application Layer

### 4.1 Component Architecture

```
External tool (opencode, Continue, Cursor, cURL, Python SDK)
  │
  │  GET  /v1/models       → lists: ["langchain-agents", "langchain-langgraph", ...]
  │  POST /v1/chat/completions  { model, messages, stream }
  │  POST /v1/ingest            { model, file, title }
  ▼
┌────────────────────────────────────────────────────────────────┐
│                    API Router (FastAPI)                        │
│  ┌──────────┐  ┌──────────────┐  ┌────────────────────────┐  │
│  │ /v1/models│  │/v1/chat/    │  │  /v1/ingest            │  │
│  │           │  │completions  │  │                        │  │
│  └──────────┘  └──────┬───────┘  └──────────┬─────────────┘  │
└────────────────────────┼────────────────────┼──────────────────┘
                         │                    │
┌────────────────────────▼─────────┐ ┌────────▼─────────────────┐
│         RAG Middleware           │ │     Pipeline Ingest      │
│  Extract model → retrieve by     │ │  Document Loader →       │
│  collection → inject context →   │ │  Text Splitter →         │
│  pass to LLM Router → return     │ │  SHA-256 dedup →         │
│  response (stream or complete)   │ │  Store in collection     │
└────────────────┬──────────────────┘ └──────────────────────────┘
                  │
┌─────────────────▼─────────────────┐
│          LLM Router                │
│  Resolves backend per model:      │
│  → Ollama / OpenAI / Claude       │
│  → LM Studio / vLLM / compatible  │
└─────────────────┬──────────────────┘
                   │
                   ▼
           LLM Backend (external)
```

### 4.2 Component Descriptions

| Component | File | Responsibility |
|---|---|---|
| **API Router** | `app/main.py` | FastAPI with 3 endpoints. Routes chat to RAG Middleware, ingest to Pipeline Ingest, models to ChromaDB listing. Handles SSE streaming. |
| **RAG Middleware** | `app/rag_middleware.py` | Extracts `model` → selects ChromaDB collection → retrieves top-5 chunks → builds context string → injects into system message. |
| **LLM Router** | `app/llm_router.py` | Resolves LLM backend via config. Builds provider-specific bodies (OpenAI-compatible, Anthropic). Supports streaming and non-streaming. Timeout: 120s. |
| **Pipeline Ingest** | `app/pipeline_ingest.py` | Selects LangChain loader by extension, splits with `RecursiveCharacterTextSplitter` (1000/200), SHA-256 dedup, upserts to ChromaDB. |
| **Models** | `app/models.py` | Pydantic models: `ChatRequest`, `ChatMessage`, `ModelInfo`, `ModelList`, `IngestResponse`. |
| **Config Loader** | `app/config_loader.py` | Loads `config.yaml` with env var resolution (`${VAR:-default}`). Resolves model-to-backend mappings. |

---

## 5. Technology Layer

### 5.1 Stack

| Component | Technology | Role |
|---|---|---|
| API Framework | Python 3.11 + FastAPI | Async HTTP, SSE streaming, Pydantic validation |
| Vector Database | ChromaDB | Multi-collection storage with built-in embedding |
| LLM Backends | Ollama, OpenAI, Claude, LM Studio, vLLM | Configurable reasoning engines |
| Document Processing | LangChain loaders + text splitters | File parsing and chunking |
| Containerization | Docker Compose | 3-service orchestration |
| Embedding Model | all-MiniLM-L6-v2 | 384-dim vectors, runs inside ChromaDB |
| HTTP Client | httpx | Async calls to LLM backends |

### 5.2 ChromaDB Multi-Collection

ChromaDB stores one collection per LangChain topic. Each collection holds: raw chunk text, 384-dim embeddings, and metadata (source, section, SHA-256 hash, collection name). Collections are created on first use via `get_or_create_collection`. Two modes: **HTTP** (standalone server at `chroma:8001`) and **in-process** (embedded for development with local persist).

### 5.3 Docker Deployment

```
┌──────────────────────────────────────────────────────────────────────┐
│                        docker-compose.yml                            │
│                                                                      │
│  ┌───────────────────────────┐    ┌──────────────────────────────┐  │
│  │  agente-proxy:8000        │    │  agente-chroma:8000          │  │
│  │  Python 3.11-slim         │    │  (host port: 8001)           │  │
│  │  FastAPI / Uvicorn        │    │  ./data/chroma/ → /chroma   │  │
│  │  RAG + LLM Router + Ingest│    └──────────────────────────────┘  │
│  └───────────────────────────┘    ┌──────────────────────────────┐  │
│       Volumes:                    │  agente-ollama:11434         │  │
│       ./documentos → /app/docs    │  ~/.ollama → /root/.ollama  │  │
│       ./data → /app/data          │  Models: lfm2:24b, llama3   │  │
│       ./config.yaml → /app/config │  mistral, qwen2.5           │  │
│                                   └──────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────────┘
```

### 5.4 LLM Backends

| Backend | Type | Default URL | Auth |
|---|---|---|---|
| **Ollama** | openai-compatible | `http://ollama:11434/v1` | none |
| **OpenAI** | openai | `https://api.openai.com/v1` | Bearer token |
| **Claude** | anthropic | `https://api.anthropic.com/v1` | x-api-key |
| **LM Studio** | openai-compatible | `http://host.docker.internal:1234/v1` | none |
| **vLLM** | openai-compatible | `http://host.docker.internal:8000/v1` | none |

---

## 6. Ingest Flow

```
POST /v1/ingest { model: "langchain-agents", file: <tutorial.md> }

  1. File Reception — FastAPI saves upload to /tmp/<uuid>.ext
  2. Loader Selection — By extension:
     .pdf → PyPDFLoader  .docx → Docx2txtLoader
     .txt/.md/.html/.csv → TextLoader
  3. Text Extraction — Loader extracts raw text
  4. Text Splitting — RecursiveCharacterTextSplitter
     chunk_size=1000, chunk_overlap=200
     separators: ["\n\n", "\n", ". ", " ", ""]
  5. Content Hashing — sha256(chunk) per chunk
  6. Duplicate Detection — skip chunks with existing hashes
  7. Metadata Assembly — { hash, source, section, collection }
  8. Upsert — collection.add(ids, documents, metadatas)
     ChromaDB auto-embeds with all-MiniLM-L6-v2
  9. Response — { status: "ok", chunks_added: 42, collection: "langchain-agents" }
```

**Idempotency**: SHA-256 hashing prevents duplicates. Re-ingesting the same document adds zero new chunks.

---

## 7. Query Flow

```
POST /v1/chat/completions { model: "langchain-agents", messages: [...], stream: true }

  1. Request Parsing — Pydantic validates ChatRequest
  2. User Message — RAG Middleware finds last role="user"
  3. Semantic Retrieval — collection.query(n_results=5)
     Returns top-5 chunks by cosine similarity
     Score = 1.0 - distance
  4. Context Building — Formats chunks with source citations:
     [1] chunk content... — Source: filename (section)
  5. System Prompt Injection — Prepends or appends:
     "You are an expert assistant answering questions using
      exclusively the context provided below. If the context
      does not contain sufficient information, say so explicitly.

      --- CONTEXT ---
      [1] ... — Source: ...
      --- END CONTEXT ---"
  6. Model Resolution — LLM Router:
     a) Is model in a backend's models list? → use that backend
     b) Is model in collection_backends? → use specified backend
     c) Default fallback → use default backend
  7. Request Forwarding — Build provider-specific body,
     set timeout=120s, POST to backend
  8. Streaming (SSE) — data: {"choices":[{"delta":{"content":"..."}}]}
     Terminator: data: [DONE]
```

---

## 8. Configuration

### 8.1 Model Resolution Priority

1. Model name found in any backend's `models` list → use that backend with exact model name
2. Model name in `collection_backends` mapping → use specified backend with its `default_model`
3. Neither → use `default` backend with its `default_model`

### 8.2 Environment Variables

| Variable | Default | Description |
|---|---|---|
| `CHROMA_HOST` | `chroma` | ChromaDB server host |
| `CHROMA_PORT` | `8001` | ChromaDB server port |
| `CHROMA_IN_PROCESS` | (empty) | `true` for embedded Chroma |
| `CHROMA_PERSIST_DIR` | from config | Persist directory for in-process mode |
| `OLLAMA_BASE_URL` | `http://ollama:11434/v1` | Ollama OpenAI-compatible URL |
| `LMSTUDIO_BASE_URL` | `http://host.docker.internal:1234/v1` | LM Studio URL |
| `VLLM_BASE_URL` | `http://host.docker.internal:8000/v1` | vLLM URL |
| `OPENAI_API_KEY` | (empty) | OpenAI API key |
| `ANTHROPIC_API_KEY` | (empty) | Claude API key |

### 8.3 config.yaml Structure

```yaml
llm_backends:
  default: ollama
  collection_backends:
    langchain-agents: ollama
    langchain-langgraph: ollama
    langchain-rag: openai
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

---

## 9. Architectural Decisions (ADRs)

| ID | Decision | Chosen | Alternatives |
|---|---|---|---|
| ADR-001 | API Framework | **FastAPI** (async, Pydantic, SSE) | Express.js, Spring Boot |
| ADR-002 | Vector Database | **ChromaDB** (local, embedded, no cloud) | Pinecone (cloud), Weaviate (overhead) |
| ADR-003 | API Protocol | **OpenAI-compatible** (`/v1/chat/completions`) | Custom API, MCP, gRPC |
| ADR-004 | Topic Separation | **Chroma collections as OpenAI models** | Namespaces, separate databases |
| ADR-005 | Chunking Strategy | **RecursiveCharacterTextSplitter** (1000/200, configurable) | Fixed-size, semantic |
| ADR-006 | Embedding Model | **all-MiniLM-L6-v2** (local, free, in ChromaDB) | OpenAI, Voyage |
| ADR-007 | Reasoning | **Delegated to external LLM** via LLM Router | Custom Python reasoning node |
| ADR-008 | MCP Server | **Removed** — tools manage their own tools natively | Keep MCP as abstraction |
| ADR-009 | Orchestration | **Simple proxy** — no LangGraph/agent loop | LangGraph-based agent |

---

## 10. Integration Examples

### 10.1 opencode

```json
// ~/.opencode/custom_config.json
{"provider": "openai", "apiBase": "http://localhost:8000/v1", "model": "langchain-agents"}
```

### 10.2 continue.dev

```json
// ~/.continue/config.json
{"models": [{"title": "LangChain Agents", "provider": "openai", "apiBase": "http://localhost:8000/v1", "model": "langchain-agents"}]}
```

### 10.3 cURL

```bash
# List models
curl http://localhost:8000/v1/models

# Query with RAG
curl http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"langchain-langgraph","messages":[{"role":"user","content":"How to create a state graph with LangGraph?"}],"stream":false}'

# Ingest a tutorial
curl -X POST http://localhost:8000/v1/ingest \
  -F "model=langchain-agents" \
  -F "file=@data/docs/15-Agent/01-Agent.ipynb"
```

### 10.4 Python

```python
import httpx
client = httpx.Client(base_url="http://localhost:8000/v1")
models = client.get("/models").json()
resp = client.post("/chat/completions", json={
    "model": "langchain-agents",
    "messages": [{"role": "user", "content": "How to build a ReAct agent?"}],
    "stream": False,
})
print(resp.json()["choices"][0]["message"]["content"])
```

---

## 11. Evolution Roadmap

| Phase | Vector DB | LLM | Deployment |
|---|---|---|---|
| **Phase 1: Prototype** | Chroma local (in-process) | Ollama local | Docker Compose (2 services) |
| **Phase 2: Multi-Collection** | Chroma multi-collection (HTTP) | Ollama + API keys | Docker Compose (3 services: proxy + chroma + ollama) |
| **Phase 3: Production** | Qdrant (scalable) | Multi-backend configurable | Docker Compose + CI/CD |

**Work Packages**: WP1 — Base Proxy (API Router + RAG + Ingest + Chroma). WP2 — Multi-Collection (LLM Router, streaming, `/v1/ingest`, dedup). WP3 — Quality & Operations (LangSmith, tests, CI/CD, docs).

---

## 12. Requirements Traceability

| Requirement | Coverage |
|---|---|
| RF1 — Document Ingestion | Pipeline Ingest with LangChain loaders (PDF, DOCX, TXT, MD, HTML, CSV) |
| RF2 — Text Chunking | `RecursiveCharacterTextSplitter`, configurable chunk_size/overlap |
| RF3 — Embeddings | ChromaDB built-in all-MiniLM-L6-v2, auto-embeds on `collection.add()` |
| RF4 — Vector Storage | ChromaDB multi-collection, one per LangChain topic |
| RF5 — Reasoning | RAG Middleware → LLM Router → external LLM |
| RF6 — External Integration | OpenAI protocol (replaces MCP) — any OpenAI-compatible tool works |
| RF7 — User Interface | `/v1/chat/completions`, `/v1/models`, `/v1/ingest` |
| RF8 — Knowledge Management | Per-collection ingest, model listing via `/v1/models` |
| Scalability | ChromaDB multi-collection; Qdrant in Phase 3 |
| Persistence | ChromaDB persist directory mounted as Docker volume |
| Idempotency | SHA-256 hashing prevents duplicate chunks |
| Security | Local LLM (Ollama) for on-premises data; API keys via env vars |
| Streaming | SSE via `sse-starlette`, token-by-token forwarding |

---

*Document generated — July 2026*
*Author: Jaime Alfredo Bonilla Perez — jaimebp@gmail.com*
