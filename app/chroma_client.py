# Author: Jaime Alfredo Bonilla Perez — jaimebp@gmail.com

import os
import chromadb
from chromadb import ClientAPI
from app.config_loader import config


_client: ClientAPI = None


def get_chroma_client() -> ClientAPI:
    global _client
    if _client is not None:
        return _client

    if os.environ.get("CHROMA_IN_PROCESS", "").lower() in ("1", "true", "yes"):
        persist = (
            os.environ.get("CHROMA_PERSIST_DIR")
            or config.chroma_config.get("persist_directory")
            or "/tmp/chroma-data"
        )
        _client = chromadb.PersistentClient(path=persist)
    else:
        host = config.chroma_config.get("host", "chroma")
        port = int(config.chroma_config.get("port", 8001))
        _client = chromadb.HttpClient(host=host, port=port)
    return _client


def get_or_create_collection(name: str):
    client = get_chroma_client()
    return client.get_or_create_collection(name)


def list_collections() -> list[str]:
    client = get_chroma_client()
    return [c.name for c in client.list_collections()]
