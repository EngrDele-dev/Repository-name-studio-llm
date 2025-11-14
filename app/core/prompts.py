from typing import List
from pydantic import BaseModel

class Message(BaseModel):
    role: str
    content: str

def format_history(messages: List[Message]) -> str:
    if len(messages) <= 1: return ""
    history = "\n".join([f"{m.role}: {m.content}" for m in messages[:-1]])
    return f"Previous conversation:\n{history}\n\nNow respond to:"
