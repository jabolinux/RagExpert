# Manual Técnico y de Usuario — OpenAI-Compatible RAG Proxy

> Versión: 1.0.0 — Julio 2026
> Repositorio: `/home/jaime/proyectos/root/proyectos/agente-aprendizaje`

---

## Índice

1. [Introducción](#1-introducción)
2. [Arquitectura del Sistema](#2-arquitectura-del-sistema)
3. [Requisitos del Sistema](#3-requisitos-del-sistema)
4. [Instalación y Despliegue](#4-instalación-y-despliegue)
5. [Configuración](#5-configuración)
6. [API de Usuario (OpenAI-Compatible)](#6-api-de-usuario)
7. [Manual de Usuario](#7-manual-de-usuario)
8. [Manual Técnico](#8-manual-técnico)
9. [Solución de Problemas](#9-solución-de-problemas)
10. [Referencia de Archivos](#10-referencia-de-archivos)

---

## 1. Introducción

### 1.1 Qué es

El **OpenAI-Compatible RAG Proxy** es un servidor que expone una base de conocimiento multi-tema como un API compatible con OpenAI. Cualquier herramienta que hable el protocolo OpenAI (opencode, continue.dev, Cursor, etc.) lo ve como un LLM más. El sistema:

1. Acepta documentos (PDF, DOCX, TXT, MD, HTML, CSV) mediante `POST /v1/ingest`
2. Los divide en fragmentos (chunks), genera embeddings y los almacena en ChromaDB
3. Cuando recibe una consulta, busca los fragmentos más relevantes en la colección indicada por el modelo
4. Inyecta el contexto recuperado en el mensaje system del LLM
5. Forwardea la consulta enriquecida al LLM backend (Ollama local, OpenAI API o Claude API)
6. Devuelve la respuesta en formato OpenAI (`/v1/chat/completions`)

### 1.2 Concepto clave: un modelo = una colección

Cada "modelo" en el API de OpenAI se corresponde con una colección en ChromaDB. Cuando un usuario selecciona el modelo `archimate` en su herramienta, el sistema:

- Busca en la colección `archimate` de Chroma
- Usa el LLM configurado por defecto (ej. Ollama con `lfm2:24b`) para generar la respuesta

### 1.3 Casos de uso

- Un desarrollador ingiere la documentación de una API y la consulta desde opencode mientras programa
- Un equipo de arquitectura ingiere guías de ArchiMate y las consulta desde su IDE
- Cualquier herramienta compatible con OpenAI API obtiene respuestas con base documental

---

## 2. Arquitectura del Sistema

### 2.1 Diagrama de Componentes

```
Herramienta externa (opencode, continue, Cursor, etc.)
  │
  │  GET  /v1/models       → lista: ["archimate", "python-api", ...]
  │  POST /v1/chat/completions  { model, messages, stream }
  │  POST /v1/ingest            { model, file, title }
  ▼
┌──────────────────────────────────────────────────────────────┐
│                  API Router (FastAPI)                        │
│  ┌──────────┐  ┌──────────────┐  ┌────────────────────────┐ │
│  │ /v1/models│  │/v1/chat/    │  │  /v1/ingest            │ │
│  │           │  │completions  │  │                        │ │
│  └──────────┘  └──────┬───────┘  └──────────┬─────────────┘ │
└────────────────────────┼────────────────────┼─────────────────┘
                         │                    │
┌────────────────────────▼─────────┐ ┌────────▼────────────────┐
│        RAG Middleware            │ │    Pipeline Ingesta     │
│                                 │ │                         │
│  1. Extrae model del request    │ │  1. Document Loaders    │
│  2. Retrieval por colección     │ │  2. Text Splitters      │
│  3. Inyecta contexto en sys msg │ │  3. Embeddings          │
│  4. Pasa al LLM Router          │ │  4. Store en colección  │
│  5. Devuelve respuesta (stream) │ │                         │
└────────────────┬─────────────────┘ └─────────────────────────┘
                 │
┌────────────────▼────────────────┐
│         LLM Router              │
│                                 │
│  Por modelo/config determina:   │
│  → Ollama local (:11434)        │
│  → OpenAI API                   │
│  → Claude API                   │
│  → Cualquier API compatible     │
└────────────────┬─────────────────┘
                 │
                 ▼
         LLM Backend externo
```

### 2.2 Diagrama de Despliegue (Docker)

```
┌──────────────────────────────────────────────────────────────────┐
│                       docker-compose.yml                         │
│                                                                  │
│  ┌─────────────────────────┐    ┌────────────────────────────┐  │
│  │  agente-proxy:8000      │    │  agente-chroma:8000        │  │
│  │  ┌───────────────────┐  │    │  (puerto host: 8001)       │  │
│  │  │ Python 3.11       │  │    │  ./data/chroma/ → /chroma  │  │
│  │  │ API Router        │  │    └────────────────────────────┘  │
│  │  │ RAG Middleware    │  │    ┌────────────────────────────┐  │
│  │  │ LLM Router        │  │    │  agente-ollama:11434       │  │
│  │  │ Pipeline Ingesta  │  │    │  ~/.ollama → /root/.ollama │  │
│  │  └───────────────────┘  │    └────────────────────────────┘  │
│  └─────────────────────────┘                                    │
│       ./documentos → /app/documentos                            │
│       ./data → /app/data                                        │
│       ./config.yaml → /app/config.yaml                          │
└──────────────────────────────────────────────────────────────────┘
```

### 2.3 Flujo de Ingesta

```
POST /v1/ingest { model: "archimate", file: <archivo> }
  │
  1. Document Loader (según extensión: PyPDFLoader, TextLoader, etc.)
  2. Text Splitter (RecursiveCharacterTextSplitter: chunk_size=1000, overlap=200)
  3. Cálculo de hash SHA-256 de cada chunk
  4. Filtro de duplicados (si el hash ya existe en la colección, se omite)
  5. Embedding automático (ChromaDB genera embeddings con all-MiniLM-L6-v2)
  6. Upsert en colección "archimate"
  7. Respuesta: { status: "ok", chunks_added: 269, collection: "archimate" }
```

### 2.4 Flujo de Consulta

```
POST /v1/chat/completions { model: "archimate", messages: [...], stream: true }
  │
  1. RAG Middleware extrae el último user_message
  2. Retrieval en colección "archimate" (top-5 chunks por similaridad coseno)
  3. Construye contexto con chunks + metadatos (fuente, sección, score)
  4. Inyecta system prompt:
       "Eres un asistente experto... --- CONTEXTO ---
        [1] chunk content... — Fuente: doc.md (sección X)
        [2] ...
        --- FIN CONTEXTO ---"
  5. LLM Router determina backend: Ollama
  6. Resuelve el nombre del modelo LLM: "archimate" → "lfm2:24b"
  7. Forward al LLM con system message aumentado
  8. Reenvía respuesta token por token (SSE) o completa
```

### 2.5 Decisiones Arquitectónicas (ADRs)

| ID | Decisión | Elegida | Alternativas |
|---|---|---|---|
| ADR-001 | Framework | FastAPI | Express.js, Spring Boot |
| ADR-002 | Base vectorial | ChromaDB | Pinecone, Weaviate |
| ADR-003 | Protocolo | OpenAI-compatible | API custom, MCP, gRPC |
| ADR-004 | Separación por temas | Colecciones Chroma | Namespaces, bases separadas |
| ADR-005 | Estrategia de chunking | RecursiveCharacterTextSplitter (1000/200) | Fija, semántica |
| ADR-006 | Modelo embeddings | all-MiniLM-L6-v2 (Chroma) | OpenAI, Voyage |
| ADR-007 | Razonamiento | Delegado al LLM externo | Nodo propio en Python |
| ADR-008 | MCP Server | Eliminado (no necesario) | Mantener capa MCP |
| ADR-009 | Orquestación | Proxy simple (sin LangGraph) | LangGraph |

---

## 3. Requisitos del Sistema

### 3.1 Hardware

| Componente | Mínimo | Recomendado |
|---|---|---|
| CPU | 2 núcleos | 4 núcleos |
| RAM | 4 GB | 8 GB |
| Disco | 10 GB | 50 GB (según documentos) |
| GPU | No necesaria | Para embeddings/LLM locales |

### 3.2 Software

- Docker Engine 24+ y Docker Compose v2+
- O bien: Python 3.11+, pip, entorno virtual

### 3.3 Puertos

| Puerto | Servicio | Uso |
|---|---|---|
| 8000 | Proxy RAG | API OpenAI-compatible |
| 8001 | ChromaDB | Base vectorial (solo interno) |
| 11434 | Ollama | LLM local (solo interno) |

---

## 4. Instalación y Despliegue

### 4.1 Con Docker (recomendado)

```bash
# 1. Ir al directorio del proyecto
cd /home/jaime/proyectos/root/proyectos/agente-aprendizaje

# 2. Configurar variables de entorno
export OPENAI_API_KEY="sk-..."        # opcional
export ANTHROPIC_API_KEY="sk-ant-..." # opcional

# 3. Descargar modelo LLM local
docker compose run ollama ollama pull lfm2:24b

# 4. Iniciar servicios
docker compose up -d

# 5. Verificar que funciona
curl http://localhost:8000/v1/models
# → {"object":"list","data":[{"id":"default","object":"model",...}]}
```

### 4.2 Script de Gestión `run.sh`

El proyecto incluye un script `run.sh` para arrancar, parar y limpiar los servicios fácilmente:

```bash
./run.sh start            # Iniciar servicios (por defecto)
./run.sh stop             # Detener servicios
./run.sh restart          # Reiniciar servicios
./run.sh status           # Ver estado de los contenedores
./run.sh logs             # Ver logs en tiempo real
./run.sh clean            # ELIMINA TODO: datos + contenedores + volúmenes
./run.sh clean-data       # Elimina solo la base vectorial (ChromaDB)
./run.sh pull-model lfm2:24b  # Descargar un modelo Ollama
./run.sh shell            # Terminal dentro del contenedor proxy
```

**Advertencia:** `./run.sh clean` borra irreversiblemente todos los datos de la base vectorial. Útil para empezar de cero. `./run.sh clean-data` solo borra ChromaDB pero deja el resto intacto.

### 4.2 Sin Docker (desarrollo local)

```bash
# 1. Crear y activar entorno virtual
python3 -m venv venv
source venv/bin/activate

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Iniciar ChromaDB (en otra terminal o en segundo plano)
chroma run --path /tmp/chroma-data --port 8001 &

# 4. Asegurar que Ollama esté corriendo
ollama serve &

# 5. Iniciar proxy
CHROMA_HOST=localhost CHROMA_PORT=8001 \
  OLLAMA_BASE_URL=http://localhost:11434/v1 \
  uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 4.3 Modo in-process (desarrollo sin ChromaDB separado)

El proxy puede funcionar con ChromaDB embebido (sin servidor separado). Útil para desarrollo rápido:

```bash
CHROMA_IN_PROCESS=true \
  CHROMA_PERSIST_DIR=/tmp/chroma-data \
  OLLAMA_BASE_URL=http://localhost:11434/v1 \
  uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 4.4 Verificación post-instalación

```bash
# Probar listado de modelos
curl http://localhost:8000/v1/models

# Probar ingesta de documento
curl -X POST http://localhost:8000/v1/ingest \
  -F "model=mi-coleccion" \
  -F "file=@documento.pdf"

# Probar consulta
curl http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"mi-coleccion","messages":[{"role":"user","content":"De qué trata?"}],"stream":false}'
```

---

## 5. Configuración

### 5.1 Archivo `config.yaml`

```yaml
llm_backends:
  default: ollama                                    # backend por defecto
  backends:
    ollama:                                          # backend local
      type: openai-compatible                        # tipo de API
      base_url: ${OLLAMA_BASE_URL:-http://ollama:11434/v1}  # URL con env-var
      api_key: ollama                                # clave (no usada por Ollama)
      default_model: lfm2:24b                        # modelo a usar para colecciones no listadas
      models:                                        # modelos conocidos de este backend
        - llama3
        - mistral
        - qwen2.5
        - lfm2:24b
    openai:
      type: openai
      api_key: ${OPENAI_API_KEY}                     # requerida
      models:
        - gpt-4o
        - gpt-4o-mini
        - gpt-4-turbo
    claude:
      type: anthropic
      api_key: ${ANTHROPIC_API_KEY}                  # requerida
      models:
        - claude-3-opus
        - claude-3-sonnet
        - claude-3-haiku

embedding:
  provider: chroma
  model: all-MiniLM-L6-v2

chroma:
  host: ${CHROMA_HOST:-chroma}                      # nombre del servicio Docker
  port: ${CHROMA_PORT:-8001}                        # puerto (8000 interno de Chroma)
  persist_directory: /app/data/chroma                # directorio de persistencia

ingest:
  chunk_size: 1000                                   # tamaño de cada fragmento
  chunk_overlap: 200                                 # solapamiento entre fragmentos
  default_collection: default                        # colección por defecto
```

### 5.2 Variables de Entorno

| Variable | Defecto | Descripción |
|---|---|---|
| `CHROMA_HOST` | `chroma` | Host del servidor ChromaDB |
| `CHROMA_PORT` | `8001` | Puerto del servidor ChromaDB |
| `CHROMA_IN_PROCESS` | (vacío) | `true` para usar Chroma embebido |
| `CHROMA_PERSIST_DIR` | del config | Directorio de persistencia para modo in-process |
| `OLLAMA_BASE_URL` | `http://ollama:11434/v1` | URL base de OpenAI-compatible de Ollama |
| `LMSTUDIO_BASE_URL` | `http://host.docker.internal:1234/v1` | URL base de LM Studio |
| `VLLM_BASE_URL` | `http://host.docker.internal:8000/v1` | URL base de vLLM |
| `OPENAI_API_KEY` | (vacío) | API key de OpenAI |
| `ANTHROPIC_API_KEY` | (vacío) | API key de Anthropic Claude |

### 5.3 Mapeo modelo → LLM

La lógica de selección de backend sigue este orden:

```
1. ¿El modelo (ej. "gpt-4o") está en models de algún backend?
   → Usa ESE backend con ESE nombre de modelo exacto

2. ¿El modelo (ej. "archimate") está en collection_backends?
   → Usa el backend indicado con su default_model

3. Ninguno de los anteriores
   → Usa el backend default con su default_model
```

**Ejemplo:** con esta configuración

```yaml
llm_backends:
  default: ollama
  collection_backends:
    archimate: vllm
    python-api: lmstudio
```

| Modelo usado | Backend | Modelo LLM enviado |
|---|---|---|
| `gpt-4o` | openai | `gpt-4o` |
| `archimate` | vllm | `mistralai/Mistral-7B-v0.1` (default_model de vllm) |
| `python-api` | lmstudio | `local-model` (default_model de lmstudio) |
| `otro-cualquiera` | ollama | `lfm2:24b` (default_model de ollama) |

### 5.4 Backends Adicionales

Además de Ollama, OpenAI y Claude, el `config.yaml` incluye ejemplos para:

**LM Studio:** corre modelos locales con API compatible OpenAI. Puerto por defecto: `http://localhost:1234/v1`. Variable de entorno: `LMSTUDIO_BASE_URL`.

**vLLM:** servidor de inferencia optimizado para GPUs. Puerto por defecto: `http://localhost:8000/v1`. Variable de entorno: `VLLM_BASE_URL`.

Ambos usan `type: openai-compatible` y funcionan con cualquier servidor que exponga API compatible con OpenAI (llama.cpp, text-gen-webui, LocalAI, etc.).

### 5.5 Acceso desde Docker a servicios del host

Si el proxy corre en Docker y el LLM está en el **host** (LM Studio, vLLM, Ollama fuera de Docker), usa `host.docker.internal` en lugar de `localhost`:

```yaml
lmstudio:
  base_url: http://host.docker.internal:1234/v1
```

En Linux, si `host.docker.internal` no funciona, usa la IP del bridge docker (`172.17.0.1`):

```bash
export LMSTUDIO_BASE_URL=http://172.17.0.1:1234/v1
docker compose up -d
```

---

## 6. API de Usuario

### 6.1 `GET /v1/models`

Lista las colecciones disponibles como modelos.

**Respuesta:**
```json
{
  "object": "list",
  "data": [
    {"id": "archimate", "object": "model", "created": 1700000000, "owned_by": "agente-aprendizaje"}
  ]
}
```

Si no hay colecciones, devuelve `["default"]`.

### 6.2 `POST /v1/chat/completions`

Chat con RAG. Soporta streaming SSE.

**Request:**
```json
{
  "model": "archimate",
  "messages": [{"role": "user", "content": "What is Archi?"}],
  "stream": false,
  "temperature": 0.7,
  "max_tokens": null
}
```

**Response (no-streaming):**
```json
{
  "id": "chatcmpl-139",
  "object": "chat.completion",
  "created": 1783472200,
  "model": "lfm2:24b",
  "choices": [{
    "index": 0,
    "message": {
      "role": "assistant",
      "content": "Archi is an open-source, cross-platform tool..."
    },
    "finish_reason": "stop"
  }],
  "usage": {
    "prompt_tokens": 1229,
    "completion_tokens": 194,
    "total_tokens": 1423
  }
}
```

**Response (streaming):**
```
data: {"id":"chatcmpl-467","object":"chat.completion.chunk",...,"choices":[{"index":0,"delta":{"role":"assistant","content":"Ar"},"finish_reason":null}]}
data: {"id":"chatcmpl-467","object":"chat.completion.chunk",...,"choices":[{"index":0,"delta":{"role":"assistant","content":"chi"},"finish_reason":null}]}
...
data: [DONE]
```

### 6.3 `POST /v1/ingest`

Sube un documento a una colección (multipart/form-data).

**Request:**
```
POST /v1/ingest
Content-Type: multipart/form-data

model: archimate
file: @guia-archimate.pdf
title: (opcional) Guía de ArchiMate
```

**Response:**
```json
{
  "status": "ok",
  "collection": "archimate",
  "chunks_added": 269,
  "document": "guia-archimate.pdf"
}
```

**Formatos soportados:** `.pdf`, `.docx`, `.txt`, `.md`, `.html`, `.csv`

### 6.4 Errores

Todos los errores siguen el formato OpenAI:

```json
{
  "error": {
    "message": "descripción del error",
    "type": "tipo_error",
    "param": null,
    "code": null
  }
}
```

| Código HTTP | Tipo | Causa |
|---|---|---|
| 400 | `bad_request` | Parámetros inválidos |
| 404 | `not_found_error` | Modelo/colección no encontrado |
| 500 | `internal_error` | Error interno del servidor |

---

## 7. Manual de Usuario

### 7.1 Ingestar un Documento

```bash
curl -X POST http://localhost:8000/v1/ingest \
  -F "model=python-api" \
  -F "file=@manual-python.pdf" \
  -F "title=Manual de Python 3.13"
```

El parámetro `model` define el nombre de la colección. Si no existe, se crea automáticamente.

### 7.2 Consultar desde opencode

Añadir al archivo de configuración (`~/.opencode/custom_config.json` o la interfaz de configuración):

```json
{
  "provider": "openai",
  "apiBase": "http://localhost:8000/v1",
  "model": "archimate"
}
```

### 7.3 Consultar desde continue.dev

```json
{
  "models": [{
    "title": "Conocimiento ArchiMate",
    "provider": "openai",
    "apiBase": "http://localhost:8000/v1",
    "model": "archimate"
  }]
}
```

### 7.4 Consultar desde cURL

```bash
curl http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "archimate",
    "messages": [
      {"role": "system", "content": "Responde en español"},
      {"role": "user", "content": "Qué es un Viewpoint en ArchiMate?"}
    ],
    "stream": false
  }'
```

### 7.5 Consultar desde código Python

```python
import httpx

client = httpx.Client(base_url="http://localhost:8000/v1")

# Listar modelos
models = client.get("/models").json()
print(models)

# Consulta con RAG
resp = client.post("/chat/completions", json={
    "model": "archimate",
    "messages": [{"role": "user", "content": "What is Archi?"}],
    "stream": False,
})
print(resp.json()["choices"][0]["message"]["content"])
```

### 7.6 Ejemplo de ciclo completo

```bash
# 1. Ingerir documento
curl -X POST http://localhost:8000/v1/ingest \
  -F "model=python-api" \
  -F "file=@manual-python.pdf"
# → {"chunks_added": 153, "collection": "python-api"}

# 2. Verificar que aparece como modelo
curl http://localhost:8000/v1/models
# → {"data": [{"id": "python-api", ...}]}

# 3. Consultar sobre el documento
curl http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"python-api","messages":[{"role":"user","content":"How to make a GET request?"}],"stream":false}'
# → Respuesta fundamentada en el documento
```

### 7.7 Buenas prácticas

- Usa nombres de modelo/colección cortos y sin espacios (ej. `python-api`, `docker-guide`)
- Si un documento es muy grande (>100 páginas), considera dividirlo en archivos más pequeños
- El sistema no duplica chunks: si re-ingieres el mismo documento, `chunks_added` será 0
- Para actualizar un documento, cambia el nombre del archivo o usa un `title` diferente

---

## 8. Manual Técnico

### 8.1 Estructura del Proyecto

```
agente-aprendizaje/
├── app/
│   ├── __init__.py           # Módulo vacío
│   ├── main.py               # FastAPI: endpoints y entrypoint
│   ├── models.py             # Pydantic models (ChatRequest, ModelList, IngestResponse)
│   ├── config_loader.py      # Carga config.yaml con resolución de env vars
│   ├── chroma_client.py      # Cliente ChromaDB (HTTP o in-process)
│   ├── rag_middleware.py     # Retrieval, build_context, inject_context_into_messages
│   ├── llm_router.py         # Dispatch a Ollama/OpenAI/Claude con streaming
│   └── pipeline_ingest.py    # Loader → Splitter → Hash → Upsert
├── config.yaml               # Configuración de backends, chroma e ingest
├── docker-compose.yml        # Orquestación: proxy + chroma + ollama
├── Dockerfile                # Construcción del contenedor del proxy
├── requirements.txt          # Dependencias Python
├── documentos/               # Volumen: documentos a ingestar
├── data/                     # Volumen: datos persistentes
│   └── chroma/               # Datos de ChromaDB (persistencia)
├── manual.md                 # Este documento
├── test_proxy.py             # Script de prueba automatizada
├── run_test.sh               # Script de prueba con servicios locales
├── arquitectura_modelo_aprendizaje.md  # Documento de arquitectura
├── requerimientos_agente_aprendizaje.md # Requerimientos originales
└── Untitled.archimate        # Modelo ArchiMate (herramienta Archi)
```

### 8.2 Descripción de Componentes

#### `app/main.py` — API Router

FastAPI con 3 endpoints:

- `GET /v1/models`: lista colecciones → `list_collections()`
- `POST /v1/chat/completions`: recibe `ChatRequest`, inyecta contexto RAG, forwardea al LLM
- `POST /v1/ingest`: recibe multipart, guarda temporalmente, llama a `ingest_file()`, limpia

#### `app/rag_middleware.py` — RAG Middleware

- `retrieve(model, query, k=5)`: consulta a ChromaDB, devuelve chunks con metadata y score
- `build_context(chunks)`: formatea chunks como texto con referencias
- `inject_context_into_messages(messages, model)`: busca el último mensaje user, hace retrieval, construye system prompt con contexto, lo inyecta

#### `app/llm_router.py` — LLM Router

- `_get_backend(model)`: busca el modelo en los backends configurados
- `_resolve_model_name(model, backend)`: si el modelo no está en la lista del backend, usa `default_model`
- `_build_url(backend)`: construye la URL según el tipo (openai, openai-compatible, anthropic)
- `_build_headers(backend)`: construye headers según el tipo
- `_build_body(...)`: construye el cuerpo de la request según el tipo
- `stream_response(...)`: streaming SSE con `httpx.AsyncClient.stream`
- `complete(...)`: response completa con `httpx.AsyncClient.post`

#### `app/pipeline_ingest.py` — Pipeline Ingesta

- `_get_loader(file_path)`: selecciona el loader según la extensión
- `_compute_hash(text)`: SHA-256 del contenido del chunk
- `_existing_hashes(collection)`: recupera todos los hashes existentes en la colección
- `ingest_file(...)`: orquesta: load → split → hash → filter → upsert

#### `app/chroma_client.py` — Cliente ChromaDB

- `get_chroma_client()`: singleton, devuelve `HttpClient` o `PersistentClient` según `CHROMA_IN_PROCESS`
- `get_or_create_collection(name)`: obtiene o crea
- `list_collections()`: lista nombres

#### `app/config_loader.py` — Config Loader

- Carga `config.yaml` desde el directorio del proyecto
- Resuelve variables de entorno con sintaxis `${VAR:-default}`
- `get_backend_for_model(model)`: busca el backend que contiene el modelo

### 8.3 Flujo de Inicialización

1. Se importa `app.config_loader` → se ejecuta `Config()` → se carga `config.yaml` → se resuelven env vars
2. Se importa `app.chroma_client` → queda listo el singleton
3. Se crea la instancia de `LLMRouter` → guarda referencia a los backends
4. Se monta la aplicación FastAPI con 3 rutas

### 8.4 Sistema de Streaming

El streaming usa **SSE (Server-Sent Events)** mediante `sse-starlette`.

1. El cliente envía `stream: true` en el body
2. `chat_completions()` retorna `StreamingResponse` con `media_type="text/event-stream"`
3. `_stream_chat()` es un generator que llama a `llm_router.stream_response()`
4. `stream_response()` itera sobre `client.stream("POST", ...)` y parsea líneas `data: `
5. Cada chunk SSE se reenvía al cliente
6. Se envía `data: [DONE]` al final

### 8.5 Sistema de Detección de Duplicados

1. Cada chunk genera un hash SHA-256 de su `page_content`
2. Antes de insertar, se recuperan todos los metadatas de la colección
3. Si el hash ya existe, el chunk se omite
4. Esto garantiza idempotencia: re-ingestar el mismo documento no duplica chunks

### 8.6 Manejo de Errores

- El `POST /v1/ingest` usa `try/finally` para asegurar que el archivo temporal se elimine
- `_existing_hashes()` captura excepciones (colección vacía)
- El LLM Router forwardea respuestas de error del backend LLM tal cual
- FastAPI maneja excepciones no capturadas con 500 Internal Server Error

### 8.7 Docker

**Dockerfile:**
- Base: `python:3.11-slim`
- Instala dependencias desde `requirements.txt`
- Copia `app/` y `config.yaml`
- Expone puerto 8000
- Entrypoint: `uvicorn app.main:app --host 0.0.0.0 --port 8000`

**docker-compose.yml:**
- `proxy`: construye desde Dockerfile, puerto 8000, volúmenes para documentos, datos y config
- `chroma`: imagen `chromadb/chroma:latest`, puerto 8001, volumen para persistencia
- `ollama`: imagen `ollama/ollama:latest`, puerto 11434, volumen para modelos (~/.ollama)

### 8.8 Tests

El archivo `test_proxy.py` es un script de prueba e2e:

```bash
python test_proxy.py <ruta_pdf> [modelo] [pregunta]
```

Realiza:
1. `GET /v1/models` — verifica que el proxy responde
2. `POST /v1/ingest` — ingesta el PDF
3. `POST /v1/chat/completions` — consulta sobre el documento
4. Reporta OK/ERROR en cada paso

El archivo `run_test.sh` levanta Chroma + proxy, ejecuta las pruebas y limpia.

### 8.9 Seguridad

- `config.yaml` usa `${OPENAI_API_KEY}` y `${ANTHROPIC_API_KEY}` que se resuelven de variables de entorno
- Las claves nunca se hardcodean
- El proxy no tiene autenticación incorporada (para entornos locales/de desarrollo)
- Para producción, añadir API key validation o desplegar detrás de un reverse proxy con auth

---

## 9. Solución de Problemas

### 9.1 El proxy no arranca

**Síntoma:** `Error: No module named 'app'`  
**Causa:** Ejecutando desde el directorio incorrecto  
**Solución:** Ejecutar desde `/home/jaime/proyectos/root/proyectos/agente-aprendizaje`

**Síntoma:** `Form data requires "python-multipart"`  
**Causa:** Falta la dependencia `python-multipart`  
**Solución:** `pip install python-multipart`

### 9.2 Error de conexión a ChromaDB

**Síntoma:** `ValueError: invalid literal for int() with base 10: '${CHROMA_PORT:-8001}'`  
**Causa:** Variables de entorno no resueltas (config antiguo)  
**Solución:** Usar la versión actual de `config_loader.py` que resuelve `${VAR:-default}`

**Síntoma:** `InternalError: Permission denied (os error 13)`  
**Causa:** Chroma in-process no puede escribir en el directorio  
**Solución:** Usar `CHROMA_PERSIST_DIR=/tmp/chroma-data`

### 9.3 Error en ingesta

**Síntoma:** `ModuleNotFoundError: No module named 'unstructured'`  
**Causa:** Usar `UnstructuredMarkdownLoader` sin tener `unstructured` instalado  
**Solución:** El código actual usa `TextLoader` para `.md` y evita esta dependencia

**Síntoma:** `ValueError: Formato no soportado: .xyz`  
**Causa:** Extensión no soportada  
**Solución:** Usar PDF, DOCX, TXT, MD, HTML o CSV

### 9.4 Error en consulta

**Síntoma:** `model 'xxx' not found`  
**Causa:** El modelo no está configurado en ningún backend y el backend por defecto no tiene `default_model`  
**Solución:** Añadir `default_model` al backend en `config.yaml`

### 9.5 ChromaDB no responde

**Síntoma:** `Connection refused` en puerto 8001  
**Causa:** ChromaDB no está corriendo  
**Solución:** 
```bash
docker compose up -d chroma
# O localmente:
chroma run --path /tmp/chroma-data --port 8001
```

---

## 10. Referencia de Archivos

| Archivo | Propósito |
|---|---|
| `app/main.py` | Punto de entrada FastAPI con 3 endpoints |
| `app/models.py` | Pydantic models de request/response |
| `app/config_loader.py` | Carga y resolución de config.yaml |
| `app/chroma_client.py` | Cliente singleton para ChromaDB |
| `app/rag_middleware.py` | Retrieval y generación de contexto RAG |
| `app/llm_router.py` | Enrutamiento de requests a LLM backends |
| `app/pipeline_ingest.py` | Pipeline de ingesta de documentos |
| `config.yaml` | Configuración del sistema |
| `docker-compose.yml` | Orquestación Docker multi-servicio |
| `Dockerfile` | Construcción del contenedor proxy |
| `requirements.txt` | Dependencias Python |
| `test_proxy.py` | Script de prueba e2e |
| `run_test.sh` | Script de prueba con servicios locales |
| `run.sh` | Script de gestión: arrancar, parar, limpiar servicios |
| `arquitectura_modelo_aprendizaje.md` | Documento de arquitectura detallado |
| `requerimientos_agente_aprendizaje.md` | Requerimientos originales del sistema |
| `Untitled.archimate` | Modelo ArchiMate (4 vistas) |
| `data/Archi User Guide.md` | Documento de ejemplo ingerido |

---

*Documento generado — Julio 2026*
*Proyecto: Agente de Aprendizaje Continuo*
