# LangChain Agent Builder — RAG-Powered Agent Factory

**Author:** Jaime Alfredo Bonilla Perez — jaimebp@gmail.com

> **Version:** 1.0.0 — July 2026

Build custom AI agents using LangChain knowledge. This is an **OpenAI-compatible RAG proxy** that ingests the complete [LangChain OpenTutorial](https://github.com/LangChain-OpenTutorial/LangChain-OpenTutorial) documentation (225+ tutorials) and lets you query it to build any kind of agent — LangGraph, tool-calling, RAG, chains, and more.

Any tool that speaks the OpenAI protocol (opencode, continue.dev, Cursor, custom scripts) sees it as just another LLM model. Select a topic, ask your question, and get answers grounded in official LangChain documentation.

---

## Table of Contents

1. [Vision](#1-vision)
2. [Architecture Overview](#2-architecture-overview)
3. [Quick Start](#3-quick-start)
4. [Usage Guide](#4-usage-guide)
5. [API Reference](#5-api-reference)
6. [Configuration](#6-configuration)
7. [Project Structure](#7-project-structure)
8. [Architectural Decisions (ADRs)](#8-architectural-decisions-adrs)
9. [Roadmap](#9-roadmap)
10. [Troubleshooting](#10-troubleshooting)

---

## 1. Vision

### 1.1 What It Is

The **LangChain Agent Builder** is a RAG-powered system that:

1. **Ingests LangChain documentation** (Agents, LangGraph, RAG, Chains, Tools, Memory, etc.) into a vector database — one collection per topic
2. **Exposes each collection as an OpenAI-compatible model** — any OpenAI client can query it
3. **Retrieves relevant LangChain knowledge** for your query and injects it as context
4. **Forwards the enriched prompt to any LLM backend** (Ollama local, OpenAI API, Claude API)
5. **Returns answers grounded in official LangChain tutorials**, with source citations

### 1.2 Core Concept: One Model = One LangChain Topic

Each "model" in the OpenAI API maps to a collection in ChromaDB containing chunks from a specific LangChain topic:

| Model name | LangChain Topic | What you can ask |
|---|---|---|
| `langchain-agents` | 15-Agent | "How to build a ReAct agent with tool calling?" |
| `langchain-langgraph` | 17-LangGraph | "How to create a state graph with conditional edges?" |
| `langchain-rag` | 12-RAG | "What's the best retrieval strategy for code docs?" |
| `langchain-chains` | 14-Chains | "How to build a multi-chain pipeline?" |
| `langchain-memory` | 05-Memory | "How to add conversation memory to an agent?" |

### 1.3 Use Cases

- **Build custom agents** by querying LangGraph + Agent tutorials
- **Learn LangChain interactively** — ask questions about chains, tools, retrievers
- **Train junior developers** on LangChain patterns through a RAG-powered Q&A interface
- **Integrate with opencode/Continue/Cursor** for AI-assisted agent development

---

## 2. Architecture Overview

### 2.1 Component Diagram

```
External tool (opencode, Continue, Cursor, etc.)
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
│                                  │ │                          │
│  1. Extracts model from request  │ │  1. Document Loaders     │
│  2. Retrieval by collection      │ │  2. Text Splitters       │
│  3. Injects context into sys msg │ │  3. Embeddings           │
│  4. Passes to LLM Router         │ │  4. Store in collection  │
│  5. Returns response (stream)    │ │                          │
└────────────────┬──────────────────┘ └──────────────────────────┘
                 │
┌────────────────▼────────────────┐
│          LLM Router              │
│                                  │
│  Per model/config determines:    │
│  → Ollama local (:11434)         │
│  → OpenAI API                    │
│  → Claude API                    │
│  → Any compatible API            │
└────────────────┬─────────────────┘
                 │
                 ▼
         LLM Backend (external)
```

### 2.2 Deployment Diagram

```
┌──────────────────────────────────────────────────────────────────┐
│                      docker-compose.yml                          │
│                                                                  │
│  ┌─────────────────────────┐    ┌────────────────────────────┐  │
│  │  agent-proxy:8000       │    │  agent-chroma:8000         │  │
│  │  ┌───────────────────┐  │    │  (host port: 8001)         │  │
│  │  │ Python 3.11       │  │    │  ./data/chroma/ → /chroma  │  │
│  │  │ API Router        │  │    └────────────────────────────┘  │
│  │  │ RAG Middleware    │  │    ┌────────────────────────────┐  │
│  │  │ LLM Router        │  │    │  agent-ollama:11434        │  │
│  │  │ Pipeline Ingest   │  │    │  ~/.ollama → /root/.ollama │  │
│  │  └───────────────────┘  │    └────────────────────────────┘  │
│  └─────────────────────────┘                                    │
│       ./documentos → /app/documentos                            │
│       ./data → /app/data                                        │
│       ./config.yaml → /app/config.yaml                          │
└──────────────────────────────────────────────────────────────────┘
```

### 2.3 Ingest Flow

```
POST /v1/ingest { model: "langchain-agents", file: <tutorial.md> }
  │
  1. Document Loader (by extension: TextLoader for .md, PyPDFLoader for .pdf, etc.)
  2. Text Splitter (RecursiveCharacterTextSplitter: chunk_size=1000, overlap=200)
  3. SHA-256 hash of each chunk
  4. Duplicate filter (skip if hash already exists in collection)
  5. Auto-embedding (ChromaDB with all-MiniLM-L6-v2)
  6. Upsert into "langchain-agents" collection
  7. Response: { status: "ok", chunks_added: 42, collection: "langchain-agents" }
```

### 2.4 Query Flow

```
POST /v1/chat/completions { model: "langchain-agents", messages: [...], stream: true }
  │
  1. RAG Middleware extracts the last user message
  2. Retrieval in "langchain-agents" collection (top-5 chunks by cosine similarity)
  3. Builds context with chunks + metadata (source, section, score)
  4. Injects system prompt:
       "You are an expert assistant... --- CONTEXT ---
        [1] chunk content... — Source: tutorial.md (section X)
        [2] ...
        --- END CONTEXT ---"
  5. LLM Router determines backend (e.g. Ollama)
  6. Resolves LLM model name: "langchain-agents" → "lfm2:24b"
  7. Forwards enriched prompt to LLM
  8. Streams response back token by token (SSE) or complete
```

---

## 3. Quick Start

### 3.1 Prerequisites

- Docker Engine 24+ and Docker Compose v2+
- Or: Python 3.11+, pip, virtualenv

### 3.2 Docker (recommended)

```bash
# 1. Clone and enter the project
cd /home/jaime/proyectos/root/proyectos/RagAgent

# 2. Set environment variables (optional — for OpenAI/Claude backends)
export OPENAI_API_KEY="sk-..."
export ANTHROPIC_API_KEY="sk-ant-..."

# 3. Download a local LLM
docker compose run ollama ollama pull lfm2:24b

# 4. Start services
docker compose up -d

# 5. Verify
curl http://localhost:8000/v1/models
# → {"object":"list","data":[{"id":"default","object":"model",...}]}
```

### 3.3 Local Development

```bash
# 1. Create virtualenv
python3 -m venv venv
source venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start ChromaDB (separate terminal)
chroma run --path /tmp/chroma-data --port 8001 &

# 4. Make sure Ollama is running
ollama serve &

# 5. Start proxy
CHROMA_HOST=localhost CHROMA_PORT=8001 \
  OLLAMA_BASE_URL=http://localhost:11434/v1 \
  uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 3.4 In-process Mode (no ChromaDB server needed)

```bash
CHROMA_IN_PROCESS=true \
  CHROMA_PERSIST_DIR=/tmp/chroma-data \
  OLLAMA_BASE_URL=http://localhost:11434/v1 \
  uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 3.5 Management Script

```bash
./run.sh start            # Start services
./run.sh stop             # Stop services
./run.sh restart          # Restart services
./run.sh status           # Show container status
./run.sh logs             # Tail logs
./run.sh clean            # DELETE ALL data + containers + volumes
./run.sh clean-data       # Delete only vector database
./run.sh pull-model lfm2:24b  # Download an Ollama model
./run.sh shell            # Open shell inside proxy container
```

**Warning:** `./run.sh clean` irreversibly deletes all vector database data.

---

## 4. Usage Guide

### 4.1 Ingest LangChain Tutorials

The project comes with 225+ LangChain tutorial files in `data/docs/`. Ingest them by topic:

```bash
# Ingest Agent tutorials
curl -X POST http://localhost:8000/v1/ingest \
  -F "model=langchain-agents" \
  -F "file=@data/docs/15-Agent/01-Agent.ipynb"

# Ingest LangGraph tutorials
curl -X POST http://localhost:8000/v1/ingest \
  -F "model=langchain-langgraph" \
  -F "file=@data/docs/17-LangGraph/01-Core-Features/01-Graph/Graph.md"

# Ingest RAG tutorials
curl -X POST http://localhost:8000/v1/ingest \
  -F "model=langchain-rag" \
  -F "file=@data/docs/12-RAG/01-RAG.ipynb"
```

> **Tip:** Use `model` as the collection name. Each topic gets its own collection, exposed as a model. You can batch-ingest entire directories.

### 4.2 Query from opencode

```json
// ~/.opencode/custom_config.json
{
  "provider": "openai",
  "apiBase": "http://localhost:8000/v1",
  "model": "langchain-agents"
}
```

### 4.3 Query from continue.dev

```json
// ~/.continue/config.json
{
  "models": [{
    "title": "LangChain Agents",
    "provider": "openai",
    "apiBase": "http://localhost:8000/v1",
    "model": "langchain-agents"
  }]
}
```

### 4.4 Query from cURL

```bash
curl http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "langchain-agents",
    "messages": [
      {"role": "system", "content": "You are a LangChain expert."},
      {"role": "user", "content": "How to build a tool-calling agent with LangGraph?"}
    ],
    "stream": false
  }'
```

### 4.5 Query from Python

```python
import httpx

client = httpx.Client(base_url="http://localhost:8000/v1")

# List models
models = client.get("/models").json()
print(models)

# Ask with RAG
resp = client.post("/chat/completions", json={
    "model": "langchain-agents",
    "messages": [{"role": "user", "content": "How to build a ReAct agent?"}],
    "stream": False,
})
print(resp.json()["choices"][0]["message"]["content"])
```

### 4.6 Complete Workflow Example

```bash
# 1. Ingest LangGraph tutorial
curl -X POST http://localhost:8000/v1/ingest \
  -F "model=langchain-langgraph" \
  -F "file=@data/docs/17-LangGraph/03-Use-Cases/01-MCP/MCP.md"
# → {"chunks_added": 87, "collection": "langchain-langgraph"}

# 2. Verify it appears as a model
curl http://localhost:8000/v1/models
# → {"data": [{"id": "langchain-langgraph", ...}]}

# 3. Ask about building MCP agents with LangGraph
curl http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"langchain-langgraph","messages":[{"role":"user","content":"How to create an MCP agent with LangGraph?"}],"stream":false}'
# → Answer grounded in the LangGraph tutorial
```

---

## 5. API Reference

### 5.1 `GET /v1/models`

Lists collections as available models.

**Response:**
```json
{
  "object": "list",
  "data": [
    {"id": "langchain-agents", "object": "model", "created": 1700000000, "owned_by": "langchain-agent-builder"}
  ]
}
```

### 5.2 `POST /v1/chat/completions`

Chat with RAG. Supports SSE streaming.

**Request:**
```json
{
  "model": "langchain-agents",
  "messages": [{"role": "user", "content": "How to build a tool-calling agent?"}],
  "stream": false,
  "temperature": 0.7,
  "max_tokens": null
}
```

**Response (non-streaming):**
```json
{
  "id": "chatcmpl-139",
  "object": "chat.completion",
  "model": "lfm2:24b",
  "choices": [{
    "index": 0,
    "message": {
      "role": "assistant",
      "content": "To build a tool-calling agent with LangGraph, you need to..."
    },
    "finish_reason": "stop"
  }]
}
```

**Response (streaming):**
```
data: {"id":"chatcmpl-467","object":"chat.completion.chunk",...,"choices":[{"index":0,"delta":{"role":"assistant","content":"To"},"finish_reason":null}]}
data: {"id":"chatcmpl-467","object":"chat.completion.chunk",...,"choices":[{"index":0,"delta":{"role":"assistant","content":" build"},"finish_reason":null}]}
...
data: [DONE]
```

### 5.3 `POST /v1/ingest`

Upload a document to a collection (multipart/form-data).

**Request:**
```
POST /v1/ingest
Content-Type: multipart/form-data

model: langchain-agents
file: @01-Agent.ipynb
title: (optional) LangChain Agent Tutorial
```

**Response:**
```json
{
  "status": "ok",
  "collection": "langchain-agents",
  "chunks_added": 42,
  "document": "01-Agent.ipynb"
}
```

**Supported formats:** `.pdf`, `.docx`, `.txt`, `.md`, `.html`, `.csv`

### 5.4 Errors

All errors follow OpenAI format:

```json
{
  "error": {
    "message": "error description",
    "type": "error_type",
    "param": null,
    "code": null
  }
}
```

| HTTP Code | Type | Cause |
|---|---|---|
| 400 | `bad_request` | Invalid parameters |
| 404 | `not_found_error` | Model/collection not found |
| 500 | `internal_error` | Internal server error |

---

## 6. Configuration

### 6.1 `config.yaml`

```yaml
llm_backends:
  default: ollama
  collection_backends:
    langchain: ollama
    python-api: lmstudio
    docker: ollama
  backends:
    ollama:
      type: openai-compatible
      base_url: ${OLLAMA_BASE_URL:-http://ollama:11434/v1}
      api_key: ollama
      default_model: lfm2:24b
      models:
        - llama3
        - mistral
        - qwen2.5
        - lfm2:24b
    openai:
      type: openai
      api_key: ${OPENAI_API_KEY}
      models:
        - gpt-4o
        - gpt-4o-mini
        - gpt-4-turbo
    claude:
      type: anthropic
      api_key: ${ANTHROPIC_API_KEY}
      models:
        - claude-3-opus
        - claude-3-sonnet
        - claude-3-haiku
    lmstudio:
      type: openai-compatible
      base_url: ${LMSTUDIO_BASE_URL:-http://host.docker.internal:1234/v1}
      api_key: not-needed
      default_model: local-model
      models: []
    vllm:
      type: openai-compatible
      base_url: ${VLLM_BASE_URL:-http://host.docker.internal:8000/v1}
      api_key: not-needed
      default_model: mistralai/Mistral-7B-v0.1
      models: []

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

### 6.2 Environment Variables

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
| `ANTHROPIC_API_KEY` | (empty) | Anthropic Claude API key |

### 6.3 Model → LLM Mapping

The backend selection follows this order:

```
1. Is the model (e.g. "gpt-4o") in any backend's models list?
   → Use THAT backend with the exact model name

2. Is the model (e.g. "langchain-agents") in collection_backends?
   → Use the specified backend with its default_model

3. Neither of the above
   → Use the default backend with its default_model
```

---

## 7. Project Structure

```
RagAgent/
├── app/
│   ├── __init__.py           # Package marker
│   ├── main.py               # FastAPI: endpoints and entrypoint
│   ├── models.py             # Pydantic models (ChatRequest, ModelList, IngestResponse)
│   ├── config_loader.py      # YAML config loader with env var resolution
│   ├── chroma_client.py      # ChromaDB client (HTTP or in-process)
│   ├── rag_middleware.py     # Retrieval, build_context, inject_context
│   ├── llm_router.py         # Dispatch to Ollama/OpenAI/Claude with streaming
│   └── pipeline_ingest.py    # Loader → Splitter → Hash → Upsert
├── config.yaml               # Backend, chroma and ingest configuration
├── docker-compose.yml        # Orchestration: proxy + chroma + ollama
├── Dockerfile                # Proxy container build
├── requirements.txt          # Python dependencies
├── README.md                 # This file
├── doc/                      # English documentation
│   ├── ARCHITECTURE.md       # Architecture document
│   ├── MANUAL.md             # Technical & user manual
│   └── REQUIREMENTS.md       # System requirements
├── doc_es/                   # Spanish documentation (original)
│   ├── readme_es.md
│   ├── arquitectura_modelo_aprendizaje.md
│   ├── manual.md
│   ├── requerimientos_agente_aprendizaje.md
│   ├── Arquitectura.archimate
│   └── Architecture/
├── data/
│   ├── docs/                 # 225 LangChain OpenTutorial files (training data)
│   └── chroma/               # ChromaDB persistence
├── documentos/               # Volume: documents to ingest
├── test_proxy.py             # Automated e2e test
├── run_test.sh               # Test runner with local services
└── run.sh                    # Service management script
```

---

## 8. Architectural Decisions (ADRs)

| ID | Decision | Chosen | Alternatives |
|---|---|---|---|
| ADR-001 | Framework | FastAPI | Express.js, Spring Boot |
| ADR-002 | Vector database | ChromaDB | Pinecone, Weaviate |
| ADR-003 | API protocol | OpenAI-compatible (`/v1/chat/completions`) | Custom API, MCP, gRPC |
| ADR-004 | Topic separation | Chroma collections as OpenAI models | Namespaces, separate databases |
| ADR-005 | Chunking strategy | RecursiveCharacterTextSplitter (1000/200) | Fixed, semantic |
| ADR-006 | Embedding model | all-MiniLM-L6-v2 (Chroma) | OpenAI, Voyage |
| ADR-007 | Reasoning | Delegated to external LLM via LLM Router | Custom Python reasoning node |
| ADR-008 | MCP Server | Removed (not needed) — external tools (opencode) manage their own tools | Keep MCP layer |
| ADR-009 | Orchestration | Simple proxy (no LangGraph) | LangGraph |

---

## 9. Roadmap

| Phase | Description | Vector DB | LLM | Deployment |
|---|---|---|---|---|
| **Phase 1: Prototype** | Basic proxy + 1 collection + simple ingest | Chroma local | Ollama local | Docker Compose (2 services) |
| **Phase 2: Multi-collection** | Streaming, multi-collection, LLM Router | Chroma multi-col | Ollama + API keys | Docker Compose (3 services) |
| **Phase 3: Production** | Qdrant, LangSmith, auth, CI/CD | Qdrant | Multi-backend configurable | Docker Compose + CI |

### Work Packages

1. **WP1 — Base Proxy**: API Router + RAG Middleware + Pipeline Ingest + Chroma
2. **WP2 — Multi-collection**: LLM Router multi-backend, streaming, /v1/ingest
3. **WP3 — Quality & Operations**: LangSmith, tests, CI/CD

---

## 10. Troubleshooting

### Proxy won't start

**Symptom:** `Error: No module named 'app'`  
**Cause:** Running from wrong directory  
**Fix:** Run from `/home/jaime/proyectos/root/proyectos/RagAgent`

**Symptom:** `Form data requires "python-multipart"`  
**Cause:** Missing `python-multipart` dependency  
**Fix:** `pip install python-multipart`

### ChromaDB connection error

**Symptom:** `ValueError: invalid literal for int() with base 10: '${CHROMA_PORT:-8001}'`  
**Cause:** Unresolved env vars in config  
**Fix:** Use current `config_loader.py` which resolves `${VAR:-default}`

### Ingest error

**Symptom:** `ValueError: Unsupported format: .xyz`  
**Cause:** Unsupported file extension  
**Fix:** Use PDF, DOCX, TXT, MD, HTML or CSV

### Query error

**Symptom:** `model 'xxx' not found`  
**Cause:** Model not configured in any backend, and default backend has no `default_model`  
**Fix:** Add `default_model` to the backend in `config.yaml`

---

*Document generated — July 2026*
*Author: Jaime Alfredo Bonilla Perez — jaimebp@gmail.com*
