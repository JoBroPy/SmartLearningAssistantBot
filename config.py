import os
from pydantic import BaseModel, ConfigDict

from dotenv import load_dotenv


# Загружаем переменные окружения из .env
load_dotenv()


class Settings(BaseModel):
    """
    Конфигурация приложения.
    Все чувствительные данные берутся из переменных окружения.
    """
    model_config = ConfigDict(frozen=True)

    TELEGRAM_BOT_TOKEN: str
    ANTHROPIC_API_KEY: str
    DATABASE_URL_ASYNC: str
    LOCAL_LLM_BASE_URL: str = "http://localhost:1234/v1"
    LOCAL_LLM_MODEL: str = "gemma-3-4b"  # имя модели, как в LM Studio
    LOCAL_LLM_API_KEY: str = "lm-studio"  # любое значение
    REDIS_URL: str


def get_settings() -> Settings:
    """
    Загружает и валидирует обязательные переменные окружения.
    """
    telegram_token = os.getenv("TELEGRAM_BOT_TOKEN")
    anthropic_api_key = os.getenv("ANTHROPIC_API_KEY")
    database_url_async = os.getenv("DATABASE_URL_ASYNC")
    redis_url = os.getenv("REDIS_URL", "redis://redis:6379")

    if not telegram_token:
        raise RuntimeError("Не задан TELEGRAM_BOT_TOKEN в .env")

    if not anthropic_api_key:
        raise RuntimeError("Не задан ANTHROPIC_API_KEY в .env")

    return Settings(
        TELEGRAM_BOT_TOKEN=telegram_token,
        ANTHROPIC_API_KEY=anthropic_api_key,
        DATABASE_URL_ASYNC=database_url_async,
        REDIS_URL=redis_url,
    )


settings = get_settings()