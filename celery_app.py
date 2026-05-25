from celery import Celery
from celery_config import broker_url, result_backend

# Создание приложения Celery
celery_app = Celery(
    'education_ai_bot',
    broker=broker_url,
    backend=result_backend,
    include=['celery_for_project.tasks.periodic_pars_tasks']
)

# Загрузка конфигурации
celery_app.config_from_object('celery_config')

if __name__ == '__main__':
    celery_app.start()