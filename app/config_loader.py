# Author: Jaime Alfredo Bonilla Perez — jaimebp@gmail.com

import yaml
import os
from pathlib import Path


class Config:
    def __init__(self, path: str | None = None):
        if path is None:
            here = Path(__file__).parent.parent
            path = str(here / "config.yaml")
        with open(path) as f:
            raw = yaml.safe_load(f)

        self.llm_backends = raw["llm_backends"]
        self.default_backend = self.llm_backends.get("default", "ollama")
        self.collection_backends = self.llm_backends.get("collection_backends", {})

        self.embedding_config = raw.get("embedding", {})
        self.chroma_config = raw.get("chroma", {})
        self.ingest_config = raw.get("ingest", {})

        self._resolve_env_vars(self.llm_backends)
        self._resolve_env_vars(self.embedding_config)
        self._resolve_env_vars(self.chroma_config)
        self._resolve_env_vars(self.ingest_config)

    def _resolve_env_vars(self, obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(v, str) and v.startswith("${"):
                    inner = v[2:-1] if v.endswith("}") else v[2:]
                    if ":-" in inner:
                        env_key, default = inner.split(":-", 1)
                        obj[k] = os.environ.get(env_key, default)
                    else:
                        obj[k] = os.environ.get(inner, "")
                else:
                    self._resolve_env_vars(v)
        elif isinstance(obj, list):
            for item in obj:
                self._resolve_env_vars(item)

    def get_backend_for_model(self, model: str) -> dict:
        backends = self.llm_backends.get("backends", {})

        for name, backend in backends.items():
            if model in backend.get("models", []):
                return backend

        backend_name = self.collection_backends.get(model)
        if backend_name and backend_name in backends:
            return backends[backend_name]

        default_name = self.default_backend
        return backends.get(default_name, {})


config = Config()
