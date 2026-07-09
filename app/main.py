import time
import uuid
import json
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import StreamingResponse
from sse_starlette.sse import EventSourceResponse

from app.models import ChatRequest, ModelList, ModelInfo, IngestResponse
from app.rag_middleware import inject_context_into_messages
from app.llm_router import llm_router
from app.pipeline_ingest import ingest_file
from app.chroma_client import list_collections

app = FastAPI(title="LangChain Agent Builder RAG")

__author__ = "Jaime Alfredo Bonilla Perez"
__email__ = "jaimebp@gmail.com"


@app.get("/v1/models")
async def get_models():
    collections = list_collections()
    models = [ModelInfo(id=c) for c in collections]
    if not models:
        models = [ModelInfo(id="default")]
    return ModelList(data=models)


@app.post("/v1/chat/completions")
async def chat_completions(request: ChatRequest):
    enriched = inject_context_into_messages(
        [m.model_dump() for m in request.messages],
        request.model,
    )

    if request.stream:
        return StreamingResponse(
            _stream_chat(request.model, enriched, request.temperature, request.max_tokens),
            media_type="text/event-stream",
        )

    resp = await llm_router.complete(
        request.model, enriched,
        temperature=request.temperature,
        max_tokens=request.max_tokens,
    )
    return resp


async def _stream_chat(model: str, messages: list, temperature: float, max_tokens: int | None):
    async for chunk in llm_router.stream_response(model, messages, temperature, max_tokens):
        yield chunk


@app.post("/v1/ingest", response_model=IngestResponse)
async def ingest_document(
    file: UploadFile = File(...),
    model: str = Form("default"),
    title: str = Form(""),
):
    suffix = Path(file.filename).suffix
    if not suffix:
        suffix = ".txt"

    temp_path = f"/tmp/ingest_{uuid.uuid4().hex}{suffix}"
    content = await file.read()
    with open(temp_path, "wb") as f:
        f.write(content)

    try:
        result = await ingest_file(
            file_path=temp_path,
            collection_name=model,
            title=title or file.filename,
        )
        return IngestResponse(
            status=result["status"],
            collection=result["collection"],
            chunks_added=result["chunks_added"],
            document=result["document"],
        )
    finally:
        Path(temp_path).unlink(missing_ok=True)
