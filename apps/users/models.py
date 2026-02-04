from django.db import models


class TelegramUser(models.Model):
    """Пользователь Telegram"""

    class Meta:
        verbose_name = 'Telegram пользователь'
        verbose_name_plural = 'Telegram пользователи'

    telegram_id = models.BigIntegerField('Telegram ID', unique=True, db_index=True)
    username = models.CharField('Username', max_length=100, blank=True)
    first_name = models.CharField('Имя', max_length=100, blank=True)
    last_name = models.CharField('Фамилия', max_length=100, blank=True)
    language_code = models.CharField('Язык', max_length=10, default='ru')

    is_active = models.BooleanField('Активен', default=True)
    is_blocked = models.BooleanField('Заблокирован', default=False)

    created_at = models.DateTimeField('Создано', auto_now_add=True)
    updated_at = models.DateTimeField('Обновлено', auto_now=True)

    def __str__(self):
        if self.username:
            return f"@{self.username}"
        return f"{self.first_name} ({self.telegram_id})"

    @property
    def full_name(self):
        parts = [self.first_name, self.last_name]
        return ' '.join(p for p in parts if p)


class Subscription(models.Model):
    """Подписка пользователя на команду"""

    class Meta:
        verbose_name = 'Подписка'
        verbose_name_plural = 'Подписки'
        unique_together = ['user', 'team']

    user = models.ForeignKey(
        TelegramUser,
        on_delete=models.CASCADE,
        related_name='subscriptions',
        verbose_name='Пользователь'
    )
    team = models.ForeignKey(
        'matches.Team',
        on_delete=models.CASCADE,
        related_name='subscriptions',
        verbose_name='Команда'
    )

    # Настройки уведомлений - за сколько дней до матча напоминать
    # Хранится как JSON массив, например: [1, 3, 7] - за 1, 3 и 7 дней
    reminder_days = models.JSONField(
        'Дни напоминаний',
        default=list,
        help_text='Список дней до матча для напоминания, например: [1, 3]'
    )

    # Получать уведомления об изменениях
    notify_on_changes = models.BooleanField('Уведомлять об изменениях', default=True)

    # Получать уведомления об отменах
    notify_on_cancel = models.BooleanField('Уведомлять об отменах', default=True)

    is_active = models.BooleanField('Активна', default=True)

    created_at = models.DateTimeField('Создано', auto_now_add=True)
    updated_at = models.DateTimeField('Обновлено', auto_now=True)

    def __str__(self):
        return f"{self.user} -> {self.team}"

    def save(self, *args, **kwargs):
        # Установить дефолтные дни напоминаний если не указаны
        if not self.reminder_days:
            from django.conf import settings
            self.reminder_days = getattr(settings, 'DEFAULT_REMINDER_DAYS', [1, 3])
        super().save(*args, **kwargs)
