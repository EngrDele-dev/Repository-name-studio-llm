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
