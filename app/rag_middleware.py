# Author: Jaime Alfredo Bonilla Perez — jaimebp@gmail.com

from app.chroma_client import get_or_create_collection


def retrieve(model: str, query: str, k: int = 5):
    collection = get_or_create_collection(model)
    results = collection.query(
        query_texts=[query],
        n_results=k,
        include=["documents", "metadatas", "distances"],
    )

    chunks = []
    if results["documents"]:
        for i, doc in enumerate(results["documents"][0]):
            metadata = results["metadatas"][0][i] if results["metadatas"] else {}
            distance = results["distances"][0][i] if results["distances"] else 0
            chunks.append({
                "content": doc,
                "metadata": metadata,
                "score": 1.0 - distance,
            })
    return chunks


def build_context(chunks: list[dict]) -> str:
    if not chunks:
        return ""

    lines = []
    for i, chunk in enumerate(chunks, 1):
        source = chunk["metadata"].get("source", "desconocido")
        section = chunk["metadata"].get("section", "")
        ref = f"{source}" + (f" ({section})" if section else "")
        lines.append(f"[{i}] {chunk['content']}\n   — Fuente: {ref}")

    return "\n\n".join(lines)


def inject_context_into_messages(messages: list[dict], model: str) -> list[dict]:
    user_msg = next((m for m in reversed(messages) if m["role"] == "user"), None)
    if not user_msg:
        return messages

    chunks = retrieve(model, user_msg["content"])
    context = build_context(chunks)

    if not context:
        return messages

    system_prompt = (
        "You are an expert assistant that answers questions using exclusively "
        "the context provided below. If the context does not contain enough "
        "information to answer, say so explicitly.\n\n"
        f"--- CONTEXT ---\n{context}\n--- END CONTEXT ---"
    )

    result = []
    has_system = False
    for m in messages:
        if m["role"] == "system":
            result.append({"role": "system", "content": f"{m['content']}\n\n{system_prompt}"})
            has_system = True
        else:
            result.append(m)

    if not has_system:
        result.insert(0, {"role": "system", "content": system_prompt})

    return result
