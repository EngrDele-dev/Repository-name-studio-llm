import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from prometheus_fastapi_instrumentator import Instrumentator
try:
    import ngrok
except ImportError:
    ngrok = None
from .api.completions import router as completions_router
from .core.config import get_settings

settings = get_settings()
limiter = Limiter(key_func=get_remote_address)
logging.basicConfig(level=settings.LOG_LEVEL, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("studio-llm")  # Updated config reload

@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.NGROK_AUTH_TOKEN and ngrok:
        ngrok.set_auth_token(settings.NGROK_AUTH_TOKEN)
        public_url = ngrok.forward(addr=settings.API_PORT, proto="http")
        logger.info(f"Public URL: {public_url}")
    yield
    if settings.NGROK_AUTH_TOKEN and ngrok:
        ngrok.disconnect()

app = FastAPI(title="Studio-Only LLM", version="2.0", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Initialize Prometheus instrumentation
instrumentator = Instrumentator()
instrumentator.instrument(app).expose(app)

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(completions_router)

@app.get("/health")
@limiter.limit(f"{settings.RATE_LIMIT_RPM}/minute")
async def health(request: Request):
    return {"status": "ok", "model": "studio-llm"}
