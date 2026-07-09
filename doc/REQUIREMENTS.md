# LangChain Agent Builder — RAG-Powered Agent Factory

**Requirements Document v1.0**

**Author:** Jaime Alfredo Bonilla Perez — jaimebp@gmail.com

---

## 1. General Objective

Build an intelligent system that reads LangChain technical documentation (Agents, LangGraph, RAG, Chains, Tools, Memory, etc.), extracts and structures knowledge, stores it persistently in a vector database, and answers natural-language questions about building LangChain agents. The system enables users to compose their own AI agents using LangChain and LangGraph patterns by querying the ingested documentation through an OpenAI-compatible API.

---

## 2. Scope

The system learns exclusively from LangChain OpenTutorial documentation stored under `docs/`. Knowledge is persisted across sessions in ChromaDB and grows incrementally as new documents are added. Two operational modes are supported:

- **Ingest mode (learn):** parse, chunk, embed, and store documents.
- **Query mode (build agents):** retrieve relevant knowledge and generate answers.

Out of scope: direct integration with external MCP servers, agent execution runtimes, or GUI dashboards.

---

## 3. General Architecture

```
┌──────────┐     ┌──────────────┐     ┌──────────────────────────┐
│  User    │────▶│  API Router  │────▶│  RAG Middleware /        │
│ (HTTP/WS)│     │  (FastAPI)   │     │  Pipeline (Ingest+Query) │
└──────────┘     └──────────────┘     └────────┬─────────────────┘
                                               │
                                    ┌──────────▼──────────┐
                                    │     ChromaDB         │
                                    │  (Vector Store)      │
                                    └──────────┬──────────┘
                                               │
                                    ┌──────────▼──────────┐
                                    │    LLM Router        │
                                    │  (Ollama/OpenAI/Claude)
                                    └──────────┬──────────┘
                                               │
                                    ┌──────────▼──────────┐
                                    │  LLM Backend         │
                                    │  (local or remote)   │
                                    └─────────────────────┘
```

No LangGraph orchestration or MCP integration lives inside the proxy — this is a simplified, stateless router architecture.

---

## 4. Functional Requirements

### RF1 — Document Ingestion

The system shall ingest documents in multiple formats: PDF, DOCX, TXT, Markdown, HTML, and CSV. Each document is identified by its SHA-256 hash to prevent duplicate ingestion. Supported via LangChain document loaders (`PyPDFLoader`, `Docx2txtLoader`, `TextLoader`, `UnstructuredMarkdownLoader`, `BSHTMLLoader`, `CSVLoader`).

### RF2 — Chunking

Documents shall be split into overlapping chunks using LangChain's `RecursiveCharacterTextSplitter` with configurable chunk size (default 1024) and overlap (default 128). Each chunk preserves source metadata (filename, page, section heading) for traceability.

### RF3 — Embeddings

Chunks shall be vectorized using a configurable embedding model. Default: `all-MiniLM-L6-v2` via `HuggingFaceEmbeddings`. Alternative models (e.g., `text-embedding-3-small`) are switchable at startup.

### RF4 — Vector Storage

Embeddings and chunks shall be stored in a persistent ChromaDB instance. Documents are organized into named collections by LangChain topic (e.g., `agents`, `langgraph`, `rag`, `chains`, `tools`, `memory`). Metadata filtering enables topic-scoped queries at retrieval time.

### RF5 — RAG Query

The system shall accept natural-language questions, retrieve the top-K semantically similar chunks (default K=5), inject them as context into the system prompt, and generate an answer via the LLM. Each answer cites the source document and chunk location.

### RF6 — *(Removed)*

MCP integration was evaluated and removed per ADR-008. External tools like `opencode` manage their own integrations independently.

### RF7 — OpenAI-Compatible API

The system shall expose a REST API compatible with the OpenAI Chat Completions schema (`POST /v1/chat/completions`). Streaming via Server-Sent Events (SSE) is supported. The API surface includes:
- `POST /v1/chat/completions` — query endpoint
- `GET /v1/collections` — list available knowledge collections
- `POST /v1/ingest` — trigger document ingestion

### RF8 — Knowledge Management

The system shall expose endpoints to:
- List all ChromaDB collections with document counts.
- Ingest new documents into a specified collection (with dedup by hash).
- Query collection status (total chunks, last update timestamp).
- *(Delete not yet implemented.)*

---

## 5. Non-Functional Requirements

| Requirement | Description |
|---|---|
| **Scalability** | Multiple collections (one per topic); each collection scales independently. |
| **Persistence** | ChromaDB data survives container restarts via mounted volumes. |
| **Extensibility** | Embedding models and LLM backends are configurable via environment variables. |
| **Observability** | Structured JSON logging to stdout; optional OpenTelemetry tracing. |
| **Security** | API-key authentication on all endpoints; no secrets in code. |
| **Cost** | Default all-MiniLM-L6-v2 runs locally (zero API cost). LLM router supports free local models via Ollama. |
| **Idempotency** | Ingestion is idempotent — re-ingesting the same document (same hash) is a no-op. |

---

## 6. Technology Stack

| Component | Technology |
|---|---|
| Runtime | Python 3.11+ |
| Framework | FastAPI with Pydantic v2 |
| Document Loaders | LangChain community loaders (PyPDF, DOCX, TXT, MD, HTML, CSV) |
| Text Splitter | LangChain `RecursiveCharacterTextSplitter` |
| Embeddings | `all-MiniLM-L6-v2` via `sentence-transformers` / `HuggingFaceEmbeddings` |
| Vector Database | ChromaDB (persistent, disk-based) |
| LLM Router | Custom abstraction supporting Ollama, OpenAI, and Anthropic backends |
| LLM Backends | Ollama (local), OpenAI GPT-4o, Anthropic Claude 3.5 Sonnet |
| Containerization | Docker + docker-compose |
| Streaming | Server-Sent Events (SSE) via `fastapi.responses.StreamingResponse` |

---

## 7. Ingest Flow (Summary)

```
1. User submits document via POST /v1/ingest (multipart or URL)
2. API Router forwards to Ingest Pipeline
3. Pipeline:
   a. Computes SHA-256 hash, checks ChromaDB for duplicates
   b. Loads document using the appropriate LangChain loader (by MIME type)
   c. Splits into chunks via RecursiveCharacterTextSplitter
   d. Generates embeddings via configured Embeddings model
   e. Stores chunks + embeddings + metadata in the target ChromaDB collection
4. Returns 201 Created with document ID, chunk count, and collection name
```

---

## 8. Query Flow (Summary)

```
1. User sends POST /v1/chat/completions with messages[] and optional collection filter
2. API Router extracts the last user message as the query
3. RAG Pipeline:
   a. Embeds the query using the same Embeddings model
   b. Performs similarity search (top-K) against target ChromaDB collection
   c. Injects retrieved chunks into the system prompt as context
   d. Sends augmented prompt to LLM Router → LLM Backend
   e. Streams response tokens back via SSE
4. Response includes citations from source documents
```

---

## 9. Success Criteria

1. A user can ingest a LangChain OpenTutorial PDF and immediately ask questions about the content.
2. The system correctly answers questions about building LangChain agents (e.g., "How do I add memory to a conversational agent?") citing the ingested tutorial.
3. Duplicate document uploads are silently ignored.
4. The system responds in under 5 seconds for queries (excluding LLM generation time).
5. Embedding and retrieval work across all supported document formats.
6. The system can switch between Ollama, OpenAI, and Claude backends without code changes.

---

## 10. Risks

| Risk | Mitigation |
|---|---|
| **Hallucination** — LLM fabricates agent-building steps not present in docs. | Inject retrieved chunks verbatim; instruct the LLM to answer only from context; add confidence scoring. |
| **Poor chunking** — chunks split mid-code or mid-table, losing meaning. | Use semantic-aware splitters; allow per-document chunk size override; add chunk overlap. |
| **Vector DB bloat** — stale or duplicate chunks accumulate. | Hash-based dedup at ingest; future work: compaction and delete endpoints. |
| **Embedding costs** — switching to paid APIs (OpenAI) increases operational cost. | Default to free local model; allow per-query model override; log embedding token usage. |

---

**Author:** Jaime Alfredo Bonilla Perez — jaimebp@gmail.com
