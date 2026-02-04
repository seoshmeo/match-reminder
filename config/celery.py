import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

app = Celery('match_reminder')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

# Celery Beat Schedule
app.conf.beat_schedule = {
    # Ежедневный обход матчей в 6:00 утра
    'sync-matches-daily': {
        'task': 'scheduler.tasks.sync_matches',
        'schedule': crontab(hour=6, minute=0),
    },
    # Проверка и отправка уведомлений каждую минуту
    'process-notifications': {
        'task': 'scheduler.tasks.process_notification_queue',
        'schedule': crontab(minute='*'),
    },
    # Создание напоминаний для предстоящих матчей каждый час
    'schedule-reminders': {
        'task': 'scheduler.tasks.schedule_match_reminders',
        'schedule': crontab(minute=0),
    },
    # Проверка пропущенных изменений каждые 6 часов
    'check-missed-changes': {
        'task': 'scheduler.tasks.check_match_changes',
        'schedule': crontab(hour='*/6', minute=15),
    },
    # Очистка старых уведомлений раз в неделю (воскресенье 3:00)
    'cleanup-old-notifications': {
        'task': 'scheduler.tasks.cleanup_old_notifications',
        'schedule': crontab(hour=3, minute=0, day_of_week=0),
    },
}
