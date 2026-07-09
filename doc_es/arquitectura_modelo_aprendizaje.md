# Arquitectura Modelo de Aprendizaje

## OpenAI-Compatible RAG Proxy + Multi-Collection Knowledge Base

> Extensión del documento de requerimientos original: `requerimientos_agente_aprendizaje.md`
> Modelo ArchiMate: `Untitled.archimate`

---

## 1. Visión Arquitectónica

Esta arquitectura expone una **base de conocimiento multi-tema como un API compatible con OpenAI**. Cualquier herramienta que hable OpenAI API (opencode, continue.dev, Cursor, etc.) la ve como un LLM más. El sistema añade contexto RAG automáticamente según el modelo/colección seleccionado y forwardea la respuesta al LLM backend configurable.

| Capa ArchiMate | Propósito |
|---|---|
| Estrategia (Strategy) | Drivers, metas y resultados de negocio que motivan el sistema |
| Motivación (Motivation) | Stakeholders, principios, requerimientos que guían las decisiones |
| Negocio (Business) | Procesos, objetos de negocio y contratos de calidad |
| Aplicación (Application) | Proxy OpenAI-compatible, RAG Middleware, Pipeline Ingesta, LLM Router |
| Tecnología (Technology) | Chroma multi-colección, LLM Backend configurable (Ollama/OpenAI/Claude), Docker |
| Implementación (Implementation & Migration) | Fases de evolución y work packages |

---

## 2. Mapa de Capas Estratégicas

### 2.1 Estrategia

- **Driver**: Necesidad de Aprendizaje Continuo
  - Un agente inteligente necesita leer documentación técnica de cualquier dominio, extraer conocimiento estructurado y almacenarlo de forma persistente para poder razonar sobre ello.
- **Goal**: Base de Conocimiento Persistente y Evolutiva
  - Construir una memoria de largo plazo que crece con cada nuevo documento, es persistente entre sesiones y permite consultas precisas con trazabilidad de fuentes.
- **Outcome**: Agente Capaz de Razonar sobre Cualquier Dominio
  - El agente responde correctamente preguntas sobre manuales que nunca vio antes de ser ingeridos, citando la fuente exacta del conocimiento usado.
- **Course of Action**: Proxy RAG + multi-colección + LLM configurable
  - Expone cada tema como un "modelo" OpenAI. El cliente elige el modelo y el sistema inyecta contexto de la colección correspondiente.

### 2.2 Motivación

- **Stakeholder**: Usuario del Conocimiento — entrega documentos y consulta el conocimiento desde su herramienta habitual.
- **Principios arquitectónicos**:
  - **Conocimiento como Activo Persistente**: el conocimiento extraído debe ser persistente, versionado, trazable y no duplicable.
  - **Separación por Temas**: cada tema/dominio es una colección independiente en la base vectorial, expuesta como un modelo OpenAI diferente.
  - **LLM agnóstico**: el sistema no debe depender de un proveedor de LLM específico; debe soportar Ollama, OpenAI, Claude y cualquier API compatible.
- **Requerimientos clave**:
  - API compatible con OpenAI (`/v1/chat/completions`, `/v1/models`)
  - Soporte multi-formato (PDF, DOCX, TXT, MD, HTML, CSV)
  - Idempotencia en ingesta (reprocesar no duplica)
  - Respuesta con trazabilidad de fuentes
  - Soporte de streaming (SSE)

---

## 3. Capa de Negocio

### 3.1 Procesos de Negocio

| Proceso | Descripción | Objeto de Negocio | Servicio de Aplicación |
|---|---|---|---|
| **Aprender de Documentos** | Ingestión: recibir documento → extraer texto → dividir en chunks → generar embeddings → almacenar en colección | Documento Técnico → Chunk de Conocimiento | Pipeline Ingesta |
| **Consultar Conocimiento** | Consulta vía OpenAI API: pregunta → buscar chunks en colección → inyectar contexto → forward a LLM → devolver respuesta | Chunk de Conocimiento → Respuesta con Fuentes | OpenAI-Compatible Proxy |
| **Gestionar Conocimiento** | Administración: listar colecciones, eliminar documentos, versionar | Documento Técnico | OpenAI-Compatible Proxy |
| **Evaluar Calidad del Aprendizaje** | Evaluación: verificar fundamentación, detectar alucinaciones (asíncrono, logging) | Respuesta con Fuentes | OpenAI-Compatible Proxy |

### 3.2 Objetos de Negocio

- **Documento Técnico**: manual, PDF, especificación, wiki o cualquier fuente de conocimiento técnico.
- **Chunk de Conocimiento**: fragmento de texto con metadatos (fuente, sección, fecha, colección) listo para ser embebido.
- **Respuesta con Fuentes**: respuesta generada que incluye citas a los documentos y secciones de origen.

### 3.3 Contrato de Calidad

Las respuestas deben estar fundamentadas en al menos un chunk recuperado de la colección correspondiente al modelo consultado. Si no hay suficiente información, el LLM debe indicarlo explícitamente.

---

## 4. Capa de Aplicación

### 4.1 Servicios de Aplicación

| Servicio | Expuesto por | Consumido por |
|---|---|---|
| **OpenAI-Compatible Proxy** | API Router (FastAPI) | Herramientas externas (opencode, continue, etc.) |
| **Pipeline Ingesta** | API Router (endpoint `/v1/ingest`) | Proceso Aprender |

### 4.2 Componentes de Aplicación

```
Herramienta externa (opencode, continue, Cursor, etc.)
  │  GET  /v1/models       → lista: ["python-api", "docker-guide", ...]
  │  POST /v1/chat/completions  { model, messages, stream }
  │  POST /v1/ingest            { model, file, title }
  ▼
┌────────────────────────────────────────────────────────────────┐
│              API Router (FastAPI)                              │
│  ┌──────────┐  ┌──────────────┐  ┌────────────────────────┐  │
│  │ /v1/models│  │/v1/chat/    │  │  /v1/ingest            │  │
│  │           │  │completions  │  │                        │  │
│  └──────────┘  └──────┬───────┘  └──────────┬─────────────┘  │
└────────────────────────┼────────────────────┼──────────────────┘
                         │                    │
┌────────────────────────▼─────────┐ ┌────────▼─────────────────┐
│        RAG Middleware            │ │    Pipeline Ingesta      │
│                                 │ │                          │
│  1. Extrae model del request    │ │  1. Document Loaders     │
│  2. Retrieval por colección     │ │  2. Text Splitters       │
│  3. Inyecta contexto en sys msg │ │  3. Embeddings           │
│  4. Pasa al LLM Router          │ │  4. Store en colección   │
│  5. Devuelve respuesta (stream) │ │                          │
└────────────────┬─────────────────┘ └──────────────────────────┘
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

### 4.3 Componentes

| Componente | Responsabilidad |
|---|---|
| **API Router** | FastAPI que expone endpoints compatibles OpenAI: `GET /v1/models`, `POST /v1/chat/completions`, `POST /v1/ingest`. Enruta a RAG Middleware o Pipeline Ingesta según el endpoint. |
| **RAG Middleware** | Intercepta `/v1/chat/completions`: extrae `model` → determina colección → retrieval semántico → inyecta contexto en system message → pasa al LLM Router. Soporta modo streaming (SSE). |
| **LLM Router** | Recibe el prompt enriquecido y el `model`. Por configuración, decide qué LLM backend usar (Ollama, OpenAI, Claude). Forwardea la request y reenvía la respuesta incluyendo las fuentes como metadato. |
| **Pipeline Ingesta** | Procesa documentos: carga con LangChain loaders → divide con text splitters → genera embeddings → almacena en la colección especificada por `model`. Detecta duplicados por hash del contenido. |

### 4.4 Pipeline Ingesta (detalle)

```
POST /v1/ingest { model: "python-api", file: <PDF> }
  │
  1. Document Loader (PDFLoader, DocxLoader, etc.)
  2. Text Splitter (RecursiveCharacterTextSplitter)
  3. Embedding (text-embedding-3-large o bge-large)
  4. Upsert en Chroma colección "python-api"
  5. Respuesta: { status: "ok", chunks_added: 42, collection: "python-api" }
```

### 4.5 Ciclo de Consulta (detalle)

```
POST /v1/chat/completions { model: "python-api", messages: [...], stream: true }
  │
  1. RAG Middleware extrae el último user_message
  2. Retrieval en colección "python-api" (top-k chunks)
  3. Inyecta:
       system: "Contexto:\n{chunks}\n\nResponde solo con esta información."
  4. LLM Router determina backend (ej. Ollama)
  5. Forward al LLM con system message aumentado
  6. Reenvía respuesta token por token (SSE)
  7. Incluye metadato: sources: [{doc, section, score}]
```

---

## 5. Capa de Tecnología

### 5.1 Nodos y Artefactos

| Componente | Tipo | Descripción |
|---|---|---|
| **Chroma Multi-Colección** | Node | Base vectorial con una colección por tema/modelo. Cada colección almacena chunks + embeddings + metadatos. |
| **Índice Vectorial Persistente** | Artifact | Archivos en disco de Chroma organizados por colección. |
| **Documentos Originales** | Artifact | Almacenamiento opcional de documentos fuente para reprocesamiento. |
| **Sistema Archivos Local** | Artifact | Directorios del host montados como volúmenes Docker: `./documentos/`, `./data/chroma/`, `./config/`. |

### 5.2 Servicios Tecnológicos

| Servicio | Provee | Conecta a |
|---|---|---|
| **Python 3.11+ Runtime** | Ejecución del proxy, RAG middleware y pipeline | API Router, RAG Middleware, Pipeline Ingesta |
| **LLM Backend (Configurable)** | Razonamiento: Ollama local, OpenAI API, Claude API | LLM Router |
| **Embedding Service** | Generación de vectores para chunks | Pipeline Ingesta |
| **Docker Container** | Despliegue reproducible con docker-compose | Python Runtime, Chroma, Ollama |
| **LangSmith (Opcional)** | Observabilidad y trazabilidad (logging de queries) | API Router |

### 5.3 Diagrama de Despliegue Local

```
┌──────────────────────────────────────────────────────────────────┐
│                       docker-compose.yml                         │
│                                                                  │
│  ┌─────────────────────────┐    ┌────────────────────────────┐  │
│  │  agente-proxy:8000      │    │  chroma-db:8001            │  │
│  │  ┌───────────────────┐  │    │  ./data/chroma/ → /chroma  │  │
│  │  │ Python 3.11       │  │    └────────────────────────────┘  │
│  │  │ API Router        │  │    ┌────────────────────────────┐  │
│  │  │ RAG Middleware    │  │    │  ollama:11434              │  │
│  │  │ LLM Router        │  │    │  modelo: llama3 / mistral  │  │
│  │  │ Pipeline Ingesta  │  │    └────────────────────────────┘  │
│  │  └───────────────────┘  │                                    │
│  └─────────────────────────┘                                    │
│       │ vol: ./documentos → /app/documentos                     │
│       │ vol: ./data → /app/data                                 │
└──────────────────────────────────────────────────────────────────┘
```

### 5.4 Configuración del LLM Backend

```yaml
# config.yaml
llm_backends:
  default: ollama
  backends:
    ollama:
      type: openai-compatible
      base_url: http://ollama:11434/v1
      models: ["*"]  # cualquier modelo disponible en Ollama
    openai:
      type: openai
      api_key: ${OPENAI_API_KEY}
      models: ["gpt-4o", "gpt-4o-mini"]
    claude:
      type: anthropic
      api_key: ${ANTHROPIC_API_KEY}
      models: ["claude-3-opus", "claude-3-sonnet"]
```

---

## 6. Integración con Herramientas Externas

### 6.1 opencode

```json
// ~/.opencode/custom_config.json
{
  "provider": "openai",
  "apiBase": "http://localhost:8000/v1",
  "model": "python-api"
}
```

### 6.2 continue.dev

```json
// ~/.continue/config.json
{
  "models": [{
    "title": "Conocimiento Python API",
    "provider": "openai",
    "apiBase": "http://localhost:8000/v1",
    "model": "python-api"
  }]
}
```

### 6.3 cURL directo

```bash
curl http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "python-api",
    "messages": [{"role": "user", "content": "Cómo se hace un GET request?"}],
    "stream": true
  }'

curl -X POST http://localhost:8000/v1/ingest \
  -F "model=python-api" \
  -F "file=@manual-python.pdf" \
  -F "title=Manual Python API"
```

---

## 7. API Reference

| Endpoint | Método | Descripción |
|---|---|---|
| `/v1/models` | GET | Lista colecciones disponibles como modelos OpenAI |
| `/v1/chat/completions` | POST | Chat con RAG. Soportes `stream: true` (SSE). |
| `/v1/ingest` | POST | Sube documento a una colección. Multipart: `model`, `file`, `title`. |

### Formato de respuesta `/v1/chat/completions`

```json
{
  "id": "chatcmpl-abc123",
  "object": "chat.completion",
  "model": "python-api",
  "choices": [{
    "index": 0,
    "message": {
      "role": "assistant",
      "content": "Para hacer un GET request usas requests.get(url)...",
      "sources": [
        {"document": "manual-python.pdf", "section": "HTTP Requests", "score": 0.92},
        {"document": "api-guide.pdf", "section": "Getting Started", "score": 0.87}
      ]
    }
  }]
}
```

En modo streaming, los `sources` se envían como último chunk con un flag especial.

---

## 8. Vista de Implementación y Evolución

| Fase | Descripción | Vector DB | LLM | Despliegue |
|---|---|---|---|---|
| **Fase 1: Prototipo** | Proxy básico + 1 colección + Ingestion simple | Chroma local | Ollama local | Docker Compose (2 servicios) |
| **Fase 2: Multi-colección** | Streaming, multi-colección, LLM Router | Chroma multi-col | Ollama + API keys | Docker Compose (3 servicios) |
| **Fase 3: Producción** | Qdrant, LangSmith, auth, CI/CD | Qdrant | Multi-backend configurable | Docker Compose + CI |

### Work Packages

1. **WP1 — Proxy Base**: API Router + RAG Middleware + Pipeline Ingesta + Chroma
2. **WP2 — Multi-colección**: LLM Router multi-backend, streaming, /v1/ingest
3. **WP3 — Calidad y Operaciones**: LangSmith, tests, CI/CD

---

## 9. Trazabilidad con Requerimientos Originales

| Requerimiento Original | Cobertura en Arquitectura |
|---|---|
| RF1 — Ingesta de documentos | Pipeline Ingesta + Doc Loaders (LangChain) |
| RF2 — Chunking | Text Splitters en Pipeline Ingesta |
| RF3 — Embeddings | Embedding Service en Pipeline Ingesta |
| RF4 — Almacenamiento vectorial | Chroma multi-colección |
| RF5 — Nodo de razonamiento | RAG Middleware + LLM Router + LLM Backend (el LLM externo razona) |
| RF6 — Integración MCP | **Eliminado**: no necesario; opencode/herramientas hablan OpenAI API directo |
| RF7 — Interfaz de uso | OpenAI-Compatible Proxy (`/v1/chat/completions`, `/v1/models`) |
| RF8 — Gestión del conocimiento | Pipeline Ingesta + colecciones por modelo |
| Escalabilidad | Qdrant multi-colección en Fase 3 |
| Persistencia | Chroma en disco |
| Idempotencia | Detección de duplicados por hash en Pipeline Ingesta |
| Seguridad | LLM local (Ollama) para datos sensibles |

---

## 10. Diagramas ArchiMate

El modelo ArchiMate completo se encuentra en `Untitled.archimate` con las siguientes vistas:

| Vista | Nombre | Contenido |
|---|---|---|
| Vista 1 | Contexto y Despliegue | Arquitectura de alto nivel: OpenAI Proxy, RAG Middleware, LLM Router, Pipeline Ingesta, Chroma multi-col, LLM Backend |
| Vista 2 | Procesos de Negocio y Valor | Stakeholders, drivers, procesos, objetos de negocio, servicios de aplicación y principios |
| Vista 3 | Flujo del Proxy (Procesamiento) | Flujo detallado: request → API Router → RAG Middleware → LLM Router → LLM Backend |
| Vista 4 | Negocio, Aplicación y Despliegue Local | 3 capas: Business Actor + UC + Procesos → OpenAI Proxy + RAG Middleware + Pipeline → Docker + Chroma + Ollama |

### Cómo abrir el modelo

1. Descargar [Archi](https://www.archimatetool.com/) (herramienta gratuita de modelado ArchiMate)
2. File → Open → seleccionar `Untitled.archimate`
3. Explorar las 4 vistas en el panel "Views"

---

## 11. Decisiones Arquitectónicas (ADRs)

| ID | Decisión | Opción Elegida | Alternativas |
|---|---|---|---|
| ADR-001 | Framework de proxy | FastAPI | Express.js, Spring Boot |
| ADR-002 | Base vectorial inicial | Chroma (local, embedded) | Pinecone (cloud), Weaviate (operacional) |
| ADR-003 | Protocolo de API | OpenAI-compatible (`/v1/chat/completions`) | API custom, MCP, gRPC |
| ADR-004 | Separación por temas | Colecciones en Chroma, expuestas como modelos OpenAI | Namespaces, bases separadas |
| ADR-005 | Estrategia de chunking | Configurable por tipo de documento | Fija (500 chars), semántica siempre |
| ADR-006 | Modelo de embeddings | Configurable (OpenAI / local) | Solo OpenAI, Solo local |
| ADR-007 | Razonamiento | Delegado al LLM externo vía LLM Router | Nodo de razonamiento propio en Python |
| ADR-008 | MCP Server | **Eliminado**: no aporta valor para proxy OpenAI. Las herramientas externas (opencode) ya gestionan sus propias tools. | Mantener MCP como capa de abstracción |

---

*Documento de Arquitectura extendido — Julio 2026*
*Basado en los requerimientos de `requerimientos_agente_aprendizaje.md`*
*Modelo ArchiMate en `Untitled.archimate`*
