# Studio-Only LLM – Production-Ready (Ports 8555 & 8556)

**Your free AI web UI → Full OpenAI-compatible LLM API**  
**No local model. No cost. Streaming. Ngrok. Monitoring.**

---

## Ports

| Service | Port |
|--------|------|
| **API** | `8555` |
| **Web UI** | `8556` |

---

## Folder Structure
studio-llm/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── core/
│   │   ├── config.py
│   │   ├── browser.py
│   │   └── prompts.py
│   └── api/
│       └── completions.py
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── Makefile
├── .env.example
└── README.md
---

## Generate All Files (LLM Instruction)

**Paste this entire README into an LLM and say:**  
> "Create the full project in folder `studio-llm` using code blocks below."

---

### `app/__init__.py`
```python
# Package marker
```
### `app/core/config.py`
```python
from pydantic_settings import BaseSettings
from functools import lru_cache

class Settings(BaseSettings):
    STUDIO_URL: str = "https://grok.x.ai/chat"
    INPUT_SELECTOR: str = "textarea[placeholder*='Ask']"
    SUBMIT_SELECTOR: str = "button:has-text('Send')"
    RESPONSE_SELECTOR: str = ".message:last-child"
    HEADLESS: bool = True
    TIMEOUT_SEC: int = 45
    MAX_RETRIES: int = 3
    NGROK_AUTH_TOKEN: str = ""
    RATE_LIMIT_RPM: int = 60
    LOG_LEVEL: str = "INFO"
    API_PORT: int = 8555
    WEBUI_PORT: int = 8556

    class Config:
        env_file = ".env"

@lru_cache()
def get_settings() -> Settings:
    return Settings()
```
### `app/core/prompts.py`
```python
from typing import List
from pydantic import BaseModel

class Message(BaseModel):
    role: str
    content: str

def format_history(messages: List[Message]) -> str:
    if len(messages) <= 1: return ""
    history = "\n".join([f"{m.role}: {m.content}" for m in messages[:-1]])
    return f"Previous conversation:\n{history}\n\nNow respond to:"
```
### `app/core/browser.py`
```python
import asyncio
from typing import AsyncGenerator
from playwright.async_api import async_playwright
from .config import get_settings

settings = get_settings()

async def ask_studio(prompt: str) -> AsyncGenerator[str, None]:
    for attempt in range(settings.MAX_RETRIES):
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=settings.HEADLESS)
                page = await (await browser.new_context()).new_page()
                await page.goto(settings.STUDIO_URL, wait_until="networkidle", timeout=30000)
                await page.fill(settings.INPUT_SELECTOR, prompt)
                await page.click(settings.SUBMIT_SELECTOR)

                last_text = ""
                start_time = asyncio.get_event_loop().time()
                while asyncio.get_event_loop().time() - start_time < settings.TIMEOUT_SEC:
                    try:
                        await page.wait_for_selector(settings.RESPONSE_SELECTOR, timeout=1000)
                        text = (await page.text_content(settings.RESPONSE_SELECTOR)).strip()
                        if text and text != last_text and len(text) > len(last_text):
                            chunk = text[len(last_text):]
                            last_text = text
                            yield chunk
                    except:
                        await asyncio.sleep(0.8)
                await browser.close()
                return
        except Exception as e:
            if attempt == settings.MAX_RETRIES - 1:
                raise e
            await asyncio.sleep(2 ** attempt)
```
### `app/api/completions.py`
```python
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
    data = await request.json()
    messages = [Message(**m) for m in data.get("messages", [])]
    if not messages: raise HTTPException(400, "No messages")

    user_msg = messages[-1].content
    full_prompt = format_history(messages) + user_msg
    stream = data.get("stream", False)

    if stream:
        async def stream_generator():
            try:
                async for chunk in ask_studio(full_prompt):
                    yield f"data: {json.dumps({'choices':[{'delta':{'content':chunk}}]})}\\n\n".encode()
                yield "data: [DONE]\n\n".encode()
            except Exception as e:
                yield f"data: {json.dumps({'error':str(e)})}\\n\n".encode()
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
```
### `app/main.py`
```python
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from prometheus_fastapi_instrumentator import Instrumentator
import ngrok
from .api.completions import router as completions_router
from .core.config import get_settings

settings = get_settings()
limiter = Limiter(key_func=get_remote_address)
logging.basicConfig(level=settings.LOG_LEVEL, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("studio-llm")

@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.NGROK_AUTH_TOKEN:
        ngrok.set_auth_token(settings.NGROK_AUTH_TOKEN)
        public_url = ngrok.forward(addr=settings.API_PORT, proto="http")
        logger.info(f"Public URL: {public_url}")
    Instrumentator().instrument(app).expose(app)
    yield
    if settings.NGROK_AUTH_TOKEN:
        ngrok.disconnect()

app = FastAPI(title="Studio-Only LLM", version="2.0", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(completions_router)

@app.get("/health")
@limiter.limit(f"{settings.RATE_LIMIT_RPM}/minute")
async def health(request: Request):
    return {"status": "ok", "model": "studio-llm"}
```
### `requirements.txt`
```txt
fastapi==0.115.0
uvicorn[standard]==0.32.0
playwright==1.47.0
pydantic==2.9.2
pydantic-settings==2.5.2
pyngrok==7.2.0
slowapi==0.1.9
prometheus-fastapi-instrumentator==9.0.0
```
### `Makefile`
```makefile
setup:
	pip install -r requirements.txt
	playwright install chromium --with-deps

run:
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8555

ngrok:
	@echo "Set NGROK_AUTH_TOKEN in .env or export"
	uvicorn app.main:app --host 0.0.0.0 --port 8555

test:
	curl -X POST http://localhost:8555/v1/chat/completions \
	  -H "Content-Type: application/json" \
	  -d '{"messages":[{"role":"user","content":"Hello"}]}'

docker:
	docker compose up -d --build
```
### `Dockerfile`
```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir -r requirements.txt && \
    playwright install chromium --with-deps && \
    playwright install-deps
EXPOSE 8555
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8555"]
```
### `docker-compose.yml`
```yaml
version: '3.9'
services:
  api:
    build: .
    ports: ["8555:8555"]
    environment:
      - NGROK_AUTH_TOKEN=${NGROK_AUTH_TOKEN}
      - LOG_LEVEL=INFO
    volumes: [.:/app]
  webui:
    image: ghcr.io/open-webui/open-webui:main
    ports: ["8556:8080"]
    environment:
      - OPENAI_API_BASE=http://api:8555/v1
      - OPENAI_API_KEY=sk-unused
    depends_on: [api]
```
### `.env.example`
```env
NGROK_AUTH_TOKEN=your_ngrok_token_here
STUDIO_URL=https://grok.x.ai/chat
INPUT_SELECTOR=textarea[placeholder*='Ask']
SUBMIT_SELECTOR=button:has-text('Send')
RESPONSE_SELECTOR=.message:last-child
RATE_LIMIT_RPM=60
LOG_LEVEL=INFO
API_PORT=8555
WEBUI_PORT=8556
```
### Run
```bash
make setup
cp .env.example .env  # Edit selectors
export $(cat .env | xargs)
make docker
```
API: http://localhost:8555
Web UI: http://localhost:8556
Metrics: http://localhost:8555/metrics
Public URL: Printed via ngrok

### Test
```python
from openai import OpenAI
client = OpenAI(base_url="http://localhost:8555/v1", api_key="x")
print(client.chat.completions.create(
    model="studio-llm",
    messages=[{"role": "user", "content": "Hi"}],
    stream=True
))
```
