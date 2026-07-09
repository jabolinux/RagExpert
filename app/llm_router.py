# Author: Jaime Alfredo Bonilla Perez — jaimebp@gmail.com

import httpx
import json
from typing import AsyncGenerator
from app.config_loader import config


class LLMRouter:
    def __init__(self):
        self.backends = config.llm_backends.get("backends", {})
        self.default = config.default_backend

    def _get_backend(self, model: str) -> dict:
        return config.get_backend_for_model(model)

    def _resolve_model_name(self, model: str, backend: dict) -> str:
        models = backend.get("models", [])
        if model in models:
            return model
        return backend.get("default_model", models[0] if models else model)

    def _build_url(self, backend: dict) -> str:
        base = backend.get("base_url", "")
        btype = backend.get("type", "openai-compatible")
        if btype in ("openai", "openai-compatible"):
            return f"{base.rstrip('/')}/chat/completions"
        if btype == "anthropic":
            return "https://api.anthropic.com/v1/messages"
        return f"{base.rstrip('/')}/chat/completions"

    def _build_headers(self, backend: dict) -> dict:
        headers = {"Content-Type": "application/json"}
        api_key = backend.get("api_key", "")
        btype = backend.get("type", "openai-compatible")

        if btype == "anthropic":
            headers["x-api-key"] = api_key
            headers["anthropic-version"] = "2023-06-01"
        elif api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        return headers

    def _build_body(self, model: str, messages: list, stream: bool, temperature: float, max_tokens: int | None) -> dict:
        backend = self._get_backend(model)
        btype = backend.get("type", "openai-compatible")
        llm_model = self._resolve_model_name(model, backend)

        if btype == "anthropic":
            system = None
            msgs = []
            for m in messages:
                if m["role"] == "system":
                    system = m["content"]
                else:
                    msgs.append({"role": m["role"], "content": m["content"]})
            body = {
                "model": model,
                "messages": msgs,
                "max_tokens": max_tokens or 4096,
            }
            if system:
                body["system"] = system
            if stream:
                body["stream"] = True
            return body

        body = {
            "model": llm_model,
            "messages": messages,
            "stream": stream,
            "temperature": temperature,
        }
        if max_tokens:
            body["max_tokens"] = max_tokens
        return body

    async def stream_response(
        self, model: str, messages: list, temperature: float = 0.7, max_tokens: int | None = None
    ) -> AsyncGenerator[str, None]:
        backend = self._get_backend(model)
        url = self._build_url(backend)
        headers = self._build_headers(backend)
        body = self._build_body(model, messages, stream=True, temperature=temperature, max_tokens=max_tokens)

        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream("POST", url, json=body, headers=headers) as resp:
                async for line in resp.aiter_lines():
                    if line.startswith("data: "):
                        data = line[6:]
                        if data.strip() == "[DONE]":
                            yield "data: [DONE]\n\n"
                            return
                        yield f"data: {data}\n\n"

    async def complete(
        self, model: str, messages: list, temperature: float = 0.7, max_tokens: int | None = None
    ) -> dict:
        backend = self._get_backend(model)
        url = self._build_url(backend)
        headers = self._build_headers(backend)
        body = self._build_body(model, messages, stream=False, temperature=temperature, max_tokens=max_tokens)

        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(url, json=body, headers=headers)
            return resp.json()


llm_router = LLMRouter()
