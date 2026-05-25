"""
Точка входа для Celery worker
Запуск: python celery_worker.py worker --loglevel=info
Запуск Celery Beat: python celery_worker.py beat --loglevel=info
"""

from celery_app import celery_app

if __name__ == '__main__':
    celery_app.start()