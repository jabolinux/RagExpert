# Author: Jaime Alfredo Bonilla Perez — jaimebp@gmail.com

from pydantic import BaseModel
from typing import Optional, List


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    model: str
    messages: List[ChatMessage]
    stream: Optional[bool] = False
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = None


class ModelInfo(BaseModel):
    id: str
    object: str = "model"
    created: int = 1700000000
    owned_by: str = "langchain-agent-builder"


class ModelList(BaseModel):
    object: str = "list"
    data: List[ModelInfo]


class IngestResponse(BaseModel):
    status: str
    collection: str
    chunks_added: int
    document: str
