# Requerimientos: Agente de Aprendizaje Continuo (LangGraph + LangChain + MCP + Base Vectorial)

## 1. Objetivo General

Diseñar un agente inteligente capaz de **leer documentación técnica (manuales, PDFs, especificaciones, wikis, etc.), extraer y estructurar el conocimiento, y almacenarlo de forma persistente en una base de datos vectorial**, para luego poder responder preguntas y razonar sobre cualquier tema aprendido, ampliando su base de conocimiento de forma incremental con cada nuevo documento.

## 2. Alcance

- El sistema debe poder "aprender" contenido de **cualquier dominio** (no limitado a un tema específico), a partir de documentos que el usuario le entregue.
- El aprendizaje debe ser **persistente entre sesiones** (no se pierde al reiniciar).
- El sistema debe poder **crecer con el tiempo**: cada nuevo manual se suma al conocimiento existente sin sobrescribirlo.
- El agente debe poder usarse tanto en modo **ingestión** (aprender) como en modo **consulta** (responder usando lo aprendido).

## 3. Arquitectura General

```
Usuario
  │
  ▼
┌─────────────────────────────┐
│   LangGraph (orquestador)   │  ← Máquina de estados / grafo de agentes
│  ┌────────────────────────┐ │
│  │ Nodo: Ingesta          │ │
│  │ Nodo: Chunking         │ │
│  │ Nodo: Embeddings       │ │
│  │ Nodo: Guardado Vector  │ │
│  │ Nodo: Retrieval        │ │
│  │ Nodo: Razonamiento LLM │ │
│  │ Nodo: Verificación     │ │
│  └────────────────────────┘ │
└─────────────────────────────┘
        │             │
        ▼             ▼
  LangChain Tools   MCP Servers
  (loaders, splitters,  (filesystem, web, APIs
   embeddings, RAG)      externas, herramientas)
        │
        ▼
  Base de Datos Vectorial
  (Chroma / Pinecone / Weaviate / PGVector / Qdrant)
```

- **LangGraph**: define el flujo de estados del agente (ingesta → aprendizaje → consulta) y permite ciclos (reintentos, verificación, auto-corrección).
- **LangChain**: provee los componentes reutilizables (document loaders, text splitters, embedding wrappers, cadenas RAG).
- **MCP (Model Context Protocol)**: expone herramientas y fuentes de datos externas de forma estandarizada (acceso a archivos, búsqueda web, APIs, otros servidores MCP) para que el agente las use como "manos y ojos".
- **Base vectorial**: memoria de largo plazo donde se graba el conocimiento extraído.

## 4. Requerimientos Funcionales

### RF1 — Ingesta de documentos
- Soportar múltiples formatos: PDF, DOCX, TXT, Markdown, HTML, CSV, y opcionalmente audio/video transcrito.
- Ingesta desde: carga manual de archivos, carpetas locales, URLs, y servidores MCP (ej. Google Drive, sistema de archivos, sitios web).
- Detección de duplicados (no reprocesar el mismo documento dos veces, salvo que haya cambiado).

### RF2 — Procesamiento y chunking
- División del texto en fragmentos (chunks) usando estrategias configurables (por tamaño, por sección, semántico).
- Preservar metadatos: fuente, título, sección, fecha de ingesta, versión del documento.
- Limpieza de texto (remover ruido, tablas mal formateadas, encabezados repetidos).

### RF3 — Generación de embeddings
- Uso de un modelo de embeddings configurable (OpenAI, Voyage, Cohere, HuggingFace local, etc.).
- Posibilidad de re-generar embeddings si se cambia de modelo sin perder el texto original.

### RF4 — Almacenamiento vectorial persistente
- Base de datos vectorial persistente en disco o remota (Chroma, Qdrant, Pinecone, Weaviate, PGVector).
- Organización por **colecciones/namespaces** (ej. por dominio, proyecto o cliente).
- Metadatos consultables para filtrado (por fuente, fecha, tipo de documento).
- Soporte de actualización incremental (agregar sin duplicar) y borrado selectivo.

### RF5 — Nodo de razonamiento (LangGraph)
- Grafo de estados con al menos estos nodos:
  1. **Router**: decide si la entrada es "aprender" o "preguntar".
  2. **Ingesta/Chunking/Embedding/Guardado** (camino de aprendizaje).
  3. **Retrieval** (búsqueda semántica + filtros de metadatos).
  4. **Generación de respuesta** (RAG) con citación de fuentes.
  5. **Verificación/autocorrección**: nodo que evalúa si la respuesta está bien fundamentada en los documentos recuperados; si no, reintenta la búsqueda.
- Memoria de corto plazo (contexto de la conversación) separada de la memoria de largo plazo (base vectorial).

### RF6 — Integración MCP
- El agente debe exponerse como **cliente MCP** (para usar herramientas externas: navegación web, sistema de archivos, APIs) y opcionalmente como **servidor MCP** (para que otros agentes/apps consuman su conocimiento).
- Herramientas mínimas vía MCP: lectura de archivos, búsqueda web, ejecución de consultas a la base vectorial.

### RF7 — Interfaz de uso
- Modo CLI o API (FastAPI) para: subir documentos, consultar el estado del conocimiento, hacer preguntas.
- Respuesta con **trazabilidad**: de qué documento y sección salió la información.

### RF8 — Gestión del conocimiento
- Listar qué se ha aprendido (documentos, fechas, cantidad de chunks).
- Eliminar o actualizar conocimiento obsoleto.
- Versionado de documentos (si se sube una nueva edición de un manual, reemplazar la anterior).

## 5. Requerimientos No Funcionales

| Categoría | Requerimiento |
|---|---|
| Escalabilidad | Debe soportar desde cientos hasta millones de chunks sin degradar el tiempo de respuesta |
| Persistencia | El conocimiento no debe perderse entre reinicios del sistema |
| Extensibilidad | Fácil agregar nuevos loaders, nuevos MCP servers o cambiar de proveedor de embeddings/LLM |
| Observabilidad | Trazas de ejecución del grafo (recomendado: LangSmith) para depurar el razonamiento |
| Seguridad | Control de acceso a documentos sensibles; opción de correr embeddings/LLM localmente si hay datos confidenciales |
| Costo | Configuración para modelos locales (Ollama, HuggingFace) como alternativa a APIs pagas |
| Idempotencia | Reprocesar un documento no debe duplicar información en la base vectorial |

## 6. Stack Tecnológico Sugerido

- **Orquestación**: LangGraph
- **Componentes RAG**: LangChain (document_loaders, text_splitters, vectorstores)
- **Protocolo de herramientas**: MCP (servidor propio + clientes a servidores MCP existentes)
- **Base vectorial**: Chroma (para prototipo local) → Qdrant o PGVector (para producción)
- **Embeddings**: OpenAI `text-embedding-3-large` o alternativa local (`bge-large`, `nomic-embed-text`)
- **LLM de razonamiento**: configurable (Claude, GPT-4, modelo local vía Ollama)
- **Observabilidad**: LangSmith
- **Backend**: Python 3.11+, FastAPI para exponer API

## 7. Flujo de Aprendizaje (resumen)

1. Usuario entrega un manual (archivo o URL).
2. Loader correspondiente extrae el texto.
3. Splitter genera chunks con metadatos.
4. Se generan embeddings de cada chunk.
5. Se almacenan en la colección vectorial correspondiente.
6. El grafo confirma cuántos chunks se agregaron y de qué documento.

## 8. Flujo de Consulta (resumen)

1. Usuario hace una pregunta.
2. Router determina que es modo "consulta".
3. Se buscan los k chunks más relevantes (similaridad + filtros de metadatos).
4. El LLM genera una respuesta usando solo esos chunks como contexto (RAG).
5. Nodo de verificación revisa que la respuesta esté respaldada por las fuentes; si no, reintenta con otra búsqueda o indica que no tiene suficiente información.
6. Se devuelve la respuesta con las fuentes citadas.

## 9. Criterios de Éxito

- El agente responde correctamente preguntas sobre un manual que nunca vio antes de ser ingerido.
- El conocimiento persiste tras reiniciar el proceso.
- Se pueden agregar nuevos documentos sin perder ni duplicar lo ya aprendido.
- Las respuestas incluyen la fuente exacta del conocimiento usado.

## 10. Riesgos y Consideraciones

- **Alucinación**: mitigar exigiendo citación obligatoria de fuente y nodo de verificación en el grafo.
- **Chunking deficiente**: manuales con tablas o diagramas requieren estrategias especiales (ej. extracción de tablas separada).
- **Crecimiento descontrolado de la base vectorial**: definir políticas de limpieza/archivado.
- **Costos de embeddings**: considerar modelos locales si el volumen de documentos es muy alto.
