from pydantic import BaseModel, Field
from app.schemas.document import DocumentSource


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = Field(default=None, min_length=1, max_length=100)


class ChatToolResult(BaseModel):
    name: str
    data: dict | list


class ChatResponse(BaseModel):
    conversation_id: str
    assistant_message: str
    answer: str
    sources: list[DocumentSource] = Field(default_factory=list)
    tools_used: list[str] = Field(default_factory=list)
    tool_results: list[ChatToolResult] = Field(default_factory=list)
