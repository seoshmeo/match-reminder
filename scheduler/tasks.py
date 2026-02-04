"""
Celery задачи для синхронизации матчей и отправки уведомлений
"""
import asyncio
import logging

from celery import shared_task
from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from apps.matches.models import Match, Team, MatchChangeHistory
from apps.matches.services import MatchService
from apps.notifications.models import NotificationQueue
from apps.notifications.services import NotificationService
from apps.users.models import Subscription

logger = logging.getLogger(__name__)


def run_async(coro):
    """Запуск async функции в sync контексте"""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@shared_task(bind=True, max_retries=3)
def sync_matches(self):
    """
    Ежедневная синхронизация матчей из всех источников

    Запускается по расписанию (6:00 утра)
    """
    logger.info("Starting matches synchronization...")

    try:
        run_async(_sync_matches_async())
        logger.info("Matches synchronization completed")

    except Exception as e:
        logger.error(f"Error syncing matches: {e}")
        self.retry(countdown=60 * 5)  # Повтор через 5 минут


async def _sync_matches_async():
    """Асинхронная синхронизация матчей"""
    from scrapers import FootballDataClient

    match_service = MatchService()
    notification_service = NotificationService()

    # Получаем данные из API
    api_key = settings.FOOTBALL_DATA_API_KEY
    if api_key:
        client = FootballDataClient(api_key)
        try:
            all_matches = await client.fetch_all_tracked_teams()

            for team_id, matches in all_matches.items():
                for match_data in matches:
                    # Синхронизируем матч
                    match, changes = match_service.sync_match(match_data)

                    if match and changes:
                        # Обрабатываем изменения
                        for change in changes:
                            if change.change_type == MatchChangeHistory.ChangeType.CANCELLED:
                                # Уведомляем об отмене
                                notification_service.notify_subscribers_about_cancel(match)
                            elif change.change_type in [
                                MatchChangeHistory.ChangeType.DATE_CHANGED,
                                MatchChangeHistory.ChangeType.TIME_CHANGED,
                                MatchChangeHistory.ChangeType.POSTPONED,
                                MatchChangeHistory.ChangeType.RESCHEDULED,
                            ]:
                                # Уведомляем об изменении и перепланируем напоминания
                                notification_service.notify_subscribers_about_change(match, change)
                                notification_service.reschedule_reminders_for_match(match)

        finally:
            await client.close()
    else:
        logger.warning("FOOTBALL_DATA_API_KEY not set, skipping API sync")


@shared_task
def schedule_match_reminders():
    """
    Создание напоминаний для предстоящих матчей

    Запускается каждый час
    """
    logger.info("Scheduling match reminders...")

    notification_service = NotificationService()

    # Получаем предстоящие матчи на ближайшие 14 дней
    from datetime import timedelta
    now = timezone.now()
    end_date = now + timedelta(days=14)

    matches = Match.objects.filter(
        match_date__gte=now,
        match_date__lte=end_date,
        status=Match.Status.SCHEDULED,
    )

    total_created = 0
    for match in matches:
        count = notification_service.schedule_reminders_for_match(match)
        total_created += count

    logger.info(f"Scheduled {total_created} reminders")
    return total_created


@shared_task
def process_notification_queue():
    """
    Обработка очереди уведомлений и отправка в Telegram

    Запускается каждую минуту
    """
    logger.info("Processing notification queue...")

    notification_service = NotificationService()

    # Получаем уведомления готовые к отправке
    pending = notification_service.get_pending_notifications(limit=50)

    if not pending:
        return 0

    # Отправляем каждое уведомление
    sent_count = 0
    for notification in pending:
        try:
            run_async(_send_notification(notification, notification_service))
            sent_count += 1
        except Exception as e:
            logger.error(f"Error processing notification {notification.id}: {e}")

    logger.info(f"Processed {sent_count} notifications")
    return sent_count


async def _send_notification(notification: NotificationQueue, notification_service: NotificationService):
    """Отправка одного уведомления"""
    from aiogram import Bot
    from django.conf import settings

    notification_service.mark_as_sending(notification)

    bot = Bot(token=settings.BOT_TOKEN)
    try:
        await bot.send_message(
            chat_id=notification.user.telegram_id,
            text=notification.message,
            parse_mode='HTML'
        )
        notification_service.mark_as_sent(notification)
        logger.info(f"Sent notification {notification.id} to {notification.user}")

    except Exception as e:
        error_msg = str(e)
        logger.error(f"Failed to send notification {notification.id}: {error_msg}")

        # Проверяем на блокировку бота пользователем
        if 'Forbidden' in error_msg or 'blocked' in error_msg.lower():
            notification.user.is_blocked = True
            await notification.user.asave()
            notification_service.mark_as_failed(notification, "User blocked the bot")
        else:
            notification_service.mark_as_failed(notification, error_msg)

    finally:
        await bot.session.close()


@shared_task
def check_match_changes():
    """
    Проверка матчей на изменения без уведомлений

    Для изменений которые могли быть пропущены
    """
    changes = MatchChangeHistory.objects.filter(
        notifications_sent=False,
        match__status__in=[Match.Status.SCHEDULED, Match.Status.POSTPONED]
    ).select_related('match')

    notification_service = NotificationService()

    for change in changes:
        if change.change_type == MatchChangeHistory.ChangeType.CANCELLED:
            notification_service.notify_subscribers_about_cancel(change.match)
        else:
            notification_service.notify_subscribers_about_change(change.match, change)

        change.notifications_sent = True
        change.save()

    return changes.count()


@shared_task
def cleanup_old_notifications():
    """
    Очистка старых отправленных уведомлений

    Запускается раз в неделю
    """
    from datetime import timedelta

    cutoff_date = timezone.now() - timedelta(days=30)

    # Удаляем отправленные уведомления старше 30 дней
    deleted, _ = NotificationQueue.objects.filter(
        status__in=[NotificationQueue.Status.SENT, NotificationQueue.Status.CANCELLED],
        created_at__lt=cutoff_date
    ).delete()

    logger.info(f"Cleaned up {deleted} old notifications")
    return deleted
