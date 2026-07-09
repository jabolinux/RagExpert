#!/usr/bin/env python3
# Author: Jaime Alfredo Bonilla Perez — jaimebp@gmail.com
"""E2E test script: ingests a file and queries it via the RAG proxy."""
import httpx
import sys
import time

BASE = "http://localhost:8000"


def test_models():
    r = httpx.get(f"{BASE}/v1/models")
    print(f"GET /v1/models: {r.status_code}")
    print(f"  Models: {r.json()['data']}")
    return r.status_code == 200


def test_ingest(file_path: str, model: str = "test"):
    with open(file_path, "rb") as f:
        files = {"file": (file_path, f, "application/octet-stream")}
        data = {"model": model, "title": file_path}
        r = httpx.post(f"{BASE}/v1/ingest", files=files, data=data)
    print(f"POST /v1/ingest: {r.status_code}")
    if r.status_code == 200:
        j = r.json()
        print(f"  Chunks added: {j['chunks_added']}")
        print(f"  Collection: {j['collection']}")
    else:
        print(f"  Error: {r.text}")
    return r.status_code == 200


def test_chat(model: str = "test", question: str = "What is this document about?"):
    r = httpx.post(
        f"{BASE}/v1/chat/completions",
        json={
            "model": model,
            "messages": [{"role": "user", "content": question}],
            "stream": False,
        },
        timeout=60,
    )
    print(f"POST /v1/chat/completions: {r.status_code}")
    if r.status_code == 200:
        j = r.json()
        content = j["choices"][0]["message"]["content"]
        print(f"  Answer: {content[:300]}...")
    else:
        print(f"  Error: {r.text}")
    return r.status_code == 200


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python test_proxy.py <file_path> [model] [question]")
        print("  Eg: python test_proxy.py tutorial.md langchain-agents 'How to build an agent?'")
        sys.exit(1)

    file_path = sys.argv[1]
    model = sys.argv[2] if len(sys.argv) > 2 else "default"
    question = sys.argv[3] if len(sys.argv) > 3 else "What is this document about?"

    print(f"Testing proxy at {BASE}")
    print(f"Model: {model}")
    print(f"File: {file_path}")
    print()

    if not test_models():
        print("ERROR: proxy not responding")
        sys.exit(1)

    print()
    if not test_ingest(file_path, model):
        print("ERROR: ingest failed")
        sys.exit(1)

    print()
    time.sleep(1)
    if not test_chat(model, question):
        print("ERROR: query failed")
        sys.exit(1)

    print()
    print("ALL OK!")
