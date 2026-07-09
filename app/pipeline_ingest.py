# Author: Jaime Alfredo Bonilla Perez — jaimebp@gmail.com

import os
import hashlib
import tempfile
from pathlib import Path
from langchain_community.document_loaders import (
    PyPDFLoader,
    Docx2txtLoader,
    TextLoader,
)
from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.chroma_client import get_or_create_collection
from app.config_loader import config


def _get_loader(file_path: str):
    ext = Path(file_path).suffix.lower()
    loaders = {
        ".pdf": PyPDFLoader,
        ".docx": Docx2txtLoader,
        ".txt": TextLoader,
        ".md": TextLoader,
        ".html": TextLoader,
        ".csv": TextLoader,
    }
    loader_cls = loaders.get(ext)
    if loader_cls is None:
        raise ValueError(f"Formato no soportado: {ext}")
    return loader_cls(file_path)


def _compute_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _existing_hashes(collection) -> set:
    existing = set()
    try:
        results = collection.get(include=["metadatas"])
        if results["metadatas"]:
            for m in results["metadatas"]:
                if h := m.get("hash"):
                    existing.add(h)
    except Exception:
        pass
    return existing


async def ingest_file(
    file_path: str,
    collection_name: str,
    title: str = "",
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> dict:
    chunk_size = chunk_size or config.ingest_config.get("chunk_size", 1000)
    chunk_overlap = chunk_overlap or config.ingest_config.get("chunk_overlap", 200)

    loader = _get_loader(file_path)
    documents = loader.load()

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_documents(documents)

    collection = get_or_create_collection(collection_name)
    existing = _existing_hashes(collection)

    ids = []
    metadatas = []
    documents_text = []
    added = 0

    for i, chunk in enumerate(chunks):
        chunk_hash = _compute_hash(chunk.page_content)
        if chunk_hash in existing:
            continue

        doc_id = f"{collection_name}_{hashlib.md5(chunk_hash.encode()).hexdigest()[:12]}"
        ids.append(doc_id)
        documents_text.append(chunk.page_content)
        metadatas.append({
            "hash": chunk_hash,
            "source": title or Path(file_path).name,
            "section": chunk.metadata.get("page", ""),
            "collection": collection_name,
        })
        added += 1

    if added > 0:
        collection.add(
            ids=ids,
            documents=documents_text,
            metadatas=metadatas,
        )

    return {
        "status": "ok",
        "collection": collection_name,
        "chunks_added": added,
        "document": title or Path(file_path).name,
    }
