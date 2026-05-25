from celery.schedules import crontab

# Конфигурация Celery
broker_url = 'redis://redis:6379/1'  # Redis для очереди задач
result_backend = 'redis://redis:6379/1'  # Redis для результатов

# Timezone
timezone = 'Europe/Moscow'
enable_utc = True

# Расписание периодических задач
beat_schedule = {
    # Пример: парсинг курсов каждый день в 3:00
    'parse-courses-daily': {
        'task': 'celery_for_project.tasks.periodic_pars_tasks.parse_new_courses',
        'schedule': crontab(hour=3, minute=0, day_of_week=0),  # В 3:00 ночи
    },
}