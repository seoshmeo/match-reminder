from django.db import models


class NotificationQueue(models.Model):
    """Очередь уведомлений"""

    class Status(models.TextChoices):
        PENDING = 'pending', 'Ожидает отправки'
        SENDING = 'sending', 'Отправляется'
        SENT = 'sent', 'Отправлено'
        FAILED = 'failed', 'Ошибка'
        CANCELLED = 'cancelled', 'Отменено'

    class NotificationType(models.TextChoices):
        REMINDER = 'reminder', 'Напоминание о матче'
        CHANGE = 'change', 'Изменение матча'
        CANCEL = 'cancel', 'Отмена матча'
        RESULT = 'result', 'Результат матча'

    class Meta:
        verbose_name = 'Уведомление'
        verbose_name_plural = 'Очередь уведомлений'
        ordering = ['scheduled_at']
        indexes = [
            models.Index(fields=['status', 'scheduled_at']),
            models.Index(fields=['user', 'status']),
        ]

    user = models.ForeignKey(
        'users.TelegramUser',
        on_delete=models.CASCADE,
        related_name='notifications',
        verbose_name='Пользователь'
    )

    match = models.ForeignKey(
        'matches.Match',
        on_delete=models.CASCADE,
        related_name='notifications',
        verbose_name='Матч',
        null=True,
        blank=True
    )

    notification_type = models.CharField(
        'Тип уведомления',
        max_length=20,
        choices=NotificationType.choices
    )

    status = models.CharField(
        'Статус',
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING
    )

    # Текст сообщения
    message = models.TextField('Сообщение')

    # Когда отправить (для отложенных уведомлений)
    scheduled_at = models.DateTimeField('Запланировано на', db_index=True)

    # Когда реально отправлено
    sent_at = models.DateTimeField('Отправлено', null=True, blank=True)

    # Количество попыток отправки
    retry_count = models.PositiveSmallIntegerField('Попытки', default=0)
    max_retries = models.PositiveSmallIntegerField('Макс. попыток', default=3)

    # Ошибка при отправке
    error_message = models.TextField('Ошибка', blank=True)

    # За сколько дней до матча это напоминание (для reminder type)
    days_before = models.PositiveSmallIntegerField('Дней до матча', null=True, blank=True)

    created_at = models.DateTimeField('Создано', auto_now_add=True)
    updated_at = models.DateTimeField('Обновлено', auto_now=True)

    def __str__(self):
        return f"{self.user} - {self.get_notification_type_display()} - {self.get_status_display()}"

    @property
    def can_retry(self):
        return self.retry_count < self.max_retries


class NotificationLog(models.Model):
    """Лог отправленных уведомлений (для аналитики)"""

    class Meta:
        verbose_name = 'Лог уведомлений'
        verbose_name_plural = 'Логи уведомлений'
        ordering = ['-created_at']

    notification = models.ForeignKey(
        NotificationQueue,
        on_delete=models.SET_NULL,
        null=True,
        related_name='logs',
        verbose_name='Уведомление'
    )

    user_telegram_id = models.BigIntegerField('Telegram ID')
    message = models.TextField('Сообщение')

    success = models.BooleanField('Успешно')
    error_message = models.TextField('Ошибка', blank=True)

    created_at = models.DateTimeField('Создано', auto_now_add=True)

    def __str__(self):
        status = "OK" if self.success else "FAIL"
        return f"[{status}] {self.user_telegram_id} - {self.created_at}"
