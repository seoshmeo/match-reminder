"""
Сервис управления уведомлениями
"""
import logging
from datetime import datetime, timedelta
from typing import Optional

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.matches.models import Match, MatchChangeHistory
from apps.users.models import TelegramUser, Subscription
from apps.notifications.models import NotificationQueue, NotificationLog

logger = logging.getLogger(__name__)


class NotificationService:
    """Сервис для работы с уведомлениями"""

    def create_match_reminder(
        self,
        user: TelegramUser,
        match: Match,
        days_before: int
    ) -> Optional[NotificationQueue]:
        """
        Создать напоминание о матче за N дней

        Args:
            user: Пользователь
            match: Матч
            days_before: За сколько дней до матча

        Returns:
            NotificationQueue или None если уведомление уже существует
        """
        # Рассчитываем время отправки
        scheduled_at = match.match_date - timedelta(days=days_before)

        # Не создаём уведомления в прошлом
        if scheduled_at <= timezone.now():
            return None

        # Проверяем что такое уведомление ещё не создано
        existing = NotificationQueue.objects.filter(
            user=user,
            match=match,
            notification_type=NotificationQueue.NotificationType.REMINDER,
            days_before=days_before,
            status__in=[
                NotificationQueue.Status.PENDING,
                NotificationQueue.Status.SENDING,
            ]
        ).exists()

        if existing:
            return None

        # Формируем сообщение
        message = self._format_reminder_message(match, days_before)

        notification = NotificationQueue.objects.create(
            user=user,
            match=match,
            notification_type=NotificationQueue.NotificationType.REMINDER,
            message=message,
            scheduled_at=scheduled_at,
            days_before=days_before,
        )

        logger.info(f"Created reminder for {user} - {match} ({days_before} days before)")
        return notification

    def create_change_notification(
        self,
        user: TelegramUser,
        match: Match,
        change: MatchChangeHistory
    ) -> NotificationQueue:
        """Создать уведомление об изменении матча"""
        message = self._format_change_message(match, change)

        notification = NotificationQueue.objects.create(
            user=user,
            match=match,
            notification_type=NotificationQueue.NotificationType.CHANGE,
            message=message,
            scheduled_at=timezone.now(),  # Отправляем сразу
        )

        logger.info(f"Created change notification for {user} - {match}")
        return notification

    def create_cancel_notification(
        self,
        user: TelegramUser,
        match: Match
    ) -> NotificationQueue:
        """Создать уведомление об отмене матча"""
        message = self._format_cancel_message(match)

        notification = NotificationQueue.objects.create(
            user=user,
            match=match,
            notification_type=NotificationQueue.NotificationType.CANCEL,
            message=message,
            scheduled_at=timezone.now(),  # Отправляем сразу
        )

        logger.info(f"Created cancel notification for {user} - {match}")
        return notification

    @transaction.atomic
    def schedule_reminders_for_match(self, match: Match) -> int:
        """
        Создать напоминания для всех подписчиков матча

        Returns:
            int: Количество созданных уведомлений
        """
        # Находим всех подписчиков на команды этого матча
        subscriptions = Subscription.objects.filter(
            Q(team=match.home_team) | Q(team=match.away_team),
            is_active=True,
            user__is_active=True,
            user__is_blocked=False,
        ).select_related('user')

        count = 0
        for subscription in subscriptions:
            for days in subscription.reminder_days:
                notification = self.create_match_reminder(
                    user=subscription.user,
                    match=match,
                    days_before=days
                )
                if notification:
                    count += 1

        logger.info(f"Scheduled {count} reminders for match {match}")
        return count

    @transaction.atomic
    def notify_subscribers_about_change(
        self,
        match: Match,
        change: MatchChangeHistory
    ) -> int:
        """
        Уведомить подписчиков об изменении матча

        Returns:
            int: Количество созданных уведомлений
        """
        subscriptions = Subscription.objects.filter(
            Q(team=match.home_team) | Q(team=match.away_team),
            is_active=True,
            notify_on_changes=True,
            user__is_active=True,
            user__is_blocked=False,
        ).select_related('user')

        count = 0
        for subscription in subscriptions:
            self.create_change_notification(
                user=subscription.user,
                match=match,
                change=change
            )
            count += 1

        # Помечаем что уведомления отправлены
        change.notifications_sent = True
        change.save()

        logger.info(f"Notified {count} subscribers about change in {match}")
        return count

    @transaction.atomic
    def notify_subscribers_about_cancel(self, match: Match) -> int:
        """
        Уведомить подписчиков об отмене матча

        Returns:
            int: Количество созданных уведомлений
        """
        subscriptions = Subscription.objects.filter(
            Q(team=match.home_team) | Q(team=match.away_team),
            is_active=True,
            notify_on_cancel=True,
            user__is_active=True,
            user__is_blocked=False,
        ).select_related('user')

        count = 0
        for subscription in subscriptions:
            self.create_cancel_notification(
                user=subscription.user,
                match=match
            )
            count += 1

        # Отменяем все pending напоминания для этого матча
        cancelled = NotificationQueue.objects.filter(
            match=match,
            notification_type=NotificationQueue.NotificationType.REMINDER,
            status=NotificationQueue.Status.PENDING,
        ).update(status=NotificationQueue.Status.CANCELLED)

        logger.info(
            f"Notified {count} subscribers about cancellation of {match}, "
            f"cancelled {cancelled} pending reminders"
        )
        return count

    @transaction.atomic
    def reschedule_reminders_for_match(self, match: Match) -> int:
        """
        Перепланировать напоминания после изменения даты матча

        1. Отменяем старые напоминания
        2. Создаём новые с обновлённой датой
        """
        # Отменяем старые pending напоминания
        old_notifications = NotificationQueue.objects.filter(
            match=match,
            notification_type=NotificationQueue.NotificationType.REMINDER,
            status=NotificationQueue.Status.PENDING,
        )

        # Собираем информацию о пользователях и настройках
        user_days = {}
        for notification in old_notifications:
            if notification.user_id not in user_days:
                user_days[notification.user_id] = []
            if notification.days_before:
                user_days[notification.user_id].append(notification.days_before)

        # Отменяем старые
        cancelled = old_notifications.update(status=NotificationQueue.Status.CANCELLED)

        # Создаём новые
        count = 0
        for user_id, days_list in user_days.items():
            try:
                user = TelegramUser.objects.get(id=user_id)
                for days in days_list:
                    notification = self.create_match_reminder(user, match, days)
                    if notification:
                        count += 1
            except TelegramUser.DoesNotExist:
                continue

        logger.info(
            f"Rescheduled reminders for {match}: cancelled {cancelled}, created {count}"
        )
        return count

    def get_pending_notifications(self, limit: int = 100) -> list[NotificationQueue]:
        """Получить уведомления готовые к отправке"""
        now = timezone.now()

        return list(NotificationQueue.objects.filter(
            status=NotificationQueue.Status.PENDING,
            scheduled_at__lte=now,
        ).select_related('user', 'match').order_by('scheduled_at')[:limit])

    def mark_as_sending(self, notification: NotificationQueue):
        """Пометить уведомление как отправляемое"""
        notification.status = NotificationQueue.Status.SENDING
        notification.save(update_fields=['status', 'updated_at'])

    def mark_as_sent(self, notification: NotificationQueue):
        """Пометить уведомление как отправленное"""
        notification.status = NotificationQueue.Status.SENT
        notification.sent_at = timezone.now()
        notification.save(update_fields=['status', 'sent_at', 'updated_at'])

        # Логируем успешную отправку
        NotificationLog.objects.create(
            notification=notification,
            user_telegram_id=notification.user.telegram_id,
            message=notification.message,
            success=True,
        )

    def mark_as_failed(self, notification: NotificationQueue, error: str):
        """Пометить уведомление как неудачное"""
        notification.retry_count += 1
        notification.error_message = error

        if notification.can_retry:
            notification.status = NotificationQueue.Status.PENDING
        else:
            notification.status = NotificationQueue.Status.FAILED

        notification.save(update_fields=[
            'status', 'retry_count', 'error_message', 'updated_at'
        ])

        # Логируем ошибку
        NotificationLog.objects.create(
            notification=notification,
            user_telegram_id=notification.user.telegram_id,
            message=notification.message,
            success=False,
            error_message=error,
        )

    def _format_reminder_message(self, match: Match, days_before: int) -> str:
        """Форматирование сообщения-напоминания"""
        date_str = match.match_date.strftime('%d.%m.%Y в %H:%M')

        if days_before == 1:
            days_text = "Завтра"
        elif days_before == 0:
            days_text = "Сегодня"
        else:
            days_text = f"Через {days_before} дней"

        message = (
            f"⚽ {days_text} матч!\n\n"
            f"🏟 {match.home_team.name} vs {match.away_team.name}\n"
            f"📅 {date_str}\n"
        )

        if match.competition:
            message += f"🏆 {match.competition}\n"

        if match.venue:
            message += f"📍 {match.venue}\n"

        return message

    def _format_change_message(self, match: Match, change: MatchChangeHistory) -> str:
        """Форматирование сообщения об изменении"""
        date_str = match.match_date.strftime('%d.%m.%Y в %H:%M')

        message = (
            f"⚠️ Изменение в расписании!\n\n"
            f"🏟 {match.home_team.name} vs {match.away_team.name}\n\n"
            f"📝 {change.description}\n\n"
            f"📅 Новая дата: {date_str}\n"
        )

        return message

    def _format_cancel_message(self, match: Match) -> str:
        """Форматирование сообщения об отмене"""
        message = (
            f"❌ Матч отменён!\n\n"
            f"🏟 {match.home_team.name} vs {match.away_team.name}\n\n"
            f"Матч был отменён. Следите за обновлениями."
        )

        return message
