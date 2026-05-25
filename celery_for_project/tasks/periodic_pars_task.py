from celery import shared_task
import asyncio
import logging

from rag.scrapper import main
from rag.rag_index import build_index

logger = logging.getLogger(__name__)


@shared_task
def parse_new_courses():
    """
    Периодическая задача: парсинг новых курсов с образовательных платформ
    """
    try:
        asyncio.run(main())
        build_index()
        logger.info("Задача парсинга курсов выполнена")
        return {'status': 'success', 'courses_parsed': 0}

    except Exception as e:
        logger.error(f"Ошибка при парсинге: {e}")
        return {'status': 'error', 'error': str(e)}
