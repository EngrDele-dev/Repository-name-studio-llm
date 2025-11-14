import json
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import StreamingResponse
from typing import List
from ..core.prompts import Message, format_history
from ..core.browser import ask_studio
from pydantic import BaseModel

router = APIRouter()

class Choice(BaseModel):
    index: int = 0
    message: Message
    finish_reason: str = "stop"

class Usage(BaseModel):
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int = 0

class ChatResponse(BaseModel):
    id: str = "chatcmpl-studio"
    object: str = "chat.completion"
    created: int
    model: str = "studio-llm"
    choices: List[Choice]
    usage: Usage

@router.post("/v1/chat/completions")
async def chat_completions(request: Request):
    try:
        data = await request.json()
    except Exception:
        raise HTTPException(400, "Invalid JSON payload")

    messages = data.get("messages", [])
    if not messages or not isinstance(messages, list):
        raise HTTPException(400, "Messages must be a non-empty list")

    try:
        messages = [Message(**m) for m in messages]
    except Exception:
        raise HTTPException(400, "Invalid message format")

    if not messages:
        raise HTTPException(400, "No valid messages")

    user_msg = messages[-1].content
    full_prompt = format_history(messages) + user_msg
    stream = data.get("stream", False)

    if stream:
        async def stream_generator():
            try:
                async for chunk in ask_studio(full_prompt):
                    yield f"data: {json.dumps({'id': 'chatcmpl-studio', 'object': 'chat.completion.chunk', 'created': int(__import__('time').time()), 'model': 'studio-llm', 'choices': [{'delta': {'content': chunk}, 'finish_reason': None, 'index': 0}]})}\n\n".encode()
                yield b"data: [DONE]\n\n"
            except Exception as e:
                yield f"data: {json.dumps({'error':str(e)})}\n\n".encode()
        return StreamingResponse(stream_generator(), media_type="text/event-stream")

    response = ""
    async for chunk in ask_studio(full_prompt):
        response += chunk

    return ChatResponse(
        created=int(__import__('time').time()),
        choices=[Choice(message=Message(role="assistant", content=response))],
        usage=Usage(
            prompt_tokens=len(full_prompt.split()),
            completion_tokens=len(response.split())
        )
    )
