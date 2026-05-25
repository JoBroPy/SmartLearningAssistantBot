import asyncio
import logging
import os

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.redis import RedisStorage
from handlers import start
from handlers import roadmap
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from config import settings
from handlers import profile


# Настраиваем логирование для удобной отладки на хакатоне
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

logger = logging.getLogger(__name__)


async def main() -> None:
    """
    Точка входа приложения.
    Создаёт Bot, Dispatcher, RedisStorage и подключает роутеры.
    """
    redis = Redis.from_url(
        settings.REDIS_URL,
        encoding="utf-8",
        decode_responses=True,
    )

    engine = create_async_engine(
        url=settings.DATABASE_URL_ASYNC,
        echo=False,
        pool_size=5,
        max_overflow=10
    )
    session_factory = async_sessionmaker(
        engine,
        expire_on_commit=False
    )

    storage = RedisStorage(redis=redis)

    bot = Bot(
        token=settings.TELEGRAM_BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN_V2),
    )

    dp = Dispatcher(storage=storage)
    dp["redis"] = redis
    dp["postgresql"] = session_factory

    # Регистрируем роутеры
    dp.include_router(start.router)
    dp.include_router(profile.router)
    dp.include_router(roadmap.router)

    try:
        logger.info("Бот запущен")
        await dp.start_polling(bot)
    finally:
        logger.info("Закрываем соединения")
        await bot.session.close()
        await redis.aclose()


if __name__ == "__main__":
    asyncio.run(main())