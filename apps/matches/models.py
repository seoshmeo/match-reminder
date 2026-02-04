from django.db import models


class Team(models.Model):
    """Команда (ПСЖ, Барселона)"""

    class Meta:
        verbose_name = 'Команда'
        verbose_name_plural = 'Команды'

    name = models.CharField('Название', max_length=100)
    name_en = models.CharField('Название (EN)', max_length=100)
    short_name = models.CharField('Краткое название', max_length=10)

    # ID команды во внешних API
    football_data_id = models.IntegerField('ID в football-data.org', null=True, blank=True)

    # URL для парсинга
    official_site_url = models.URLField('URL официального сайта', blank=True)

    logo_url = models.URLField('URL логотипа', blank=True)

    created_at = models.DateTimeField('Создано', auto_now_add=True)
    updated_at = models.DateTimeField('Обновлено', auto_now=True)

    def __str__(self):
        return self.name


class Match(models.Model):
    """Матч"""

    class Status(models.TextChoices):
        SCHEDULED = 'scheduled', 'Запланирован'
        POSTPONED = 'postponed', 'Перенесён'
        CANCELLED = 'cancelled', 'Отменён'
        IN_PLAY = 'in_play', 'Идёт'
        FINISHED = 'finished', 'Завершён'

    class Meta:
        verbose_name = 'Матч'
        verbose_name_plural = 'Матчи'
        ordering = ['match_date']
        indexes = [
            models.Index(fields=['match_date', 'status']),
            models.Index(fields=['status']),
        ]

    home_team = models.ForeignKey(
        Team,
        on_delete=models.CASCADE,
        related_name='home_matches',
        verbose_name='Хозяева'
    )
    away_team = models.ForeignKey(
        Team,
        on_delete=models.CASCADE,
        related_name='away_matches',
        verbose_name='Гости'
    )

    match_date = models.DateTimeField('Дата и время матча')

    competition = models.CharField('Турнир', max_length=200, blank=True)
    venue = models.CharField('Стадион', max_length=200, blank=True)

    status = models.CharField(
        'Статус',
        max_length=20,
        choices=Status.choices,
        default=Status.SCHEDULED
    )

    # Результат (если матч завершён)
    home_score = models.PositiveSmallIntegerField('Голы хозяев', null=True, blank=True)
    away_score = models.PositiveSmallIntegerField('Голы гостей', null=True, blank=True)

    # Внешние ID
    football_data_id = models.IntegerField('ID в football-data.org', null=True, blank=True, unique=True)
    external_id = models.CharField('Внешний ID', max_length=100, blank=True, db_index=True)

    # Источник данных
    source = models.CharField('Источник', max_length=50, default='api')

    # Флаг изменений
    has_changes = models.BooleanField('Есть изменения', default=False)

    created_at = models.DateTimeField('Создано', auto_now_add=True)
    updated_at = models.DateTimeField('Обновлено', auto_now=True)

    def __str__(self):
        return f"{self.home_team} vs {self.away_team} - {self.match_date.strftime('%d.%m.%Y %H:%M')}"

    @property
    def is_upcoming(self):
        """Матч ещё не начался"""
        from django.utils import timezone
        return self.status == self.Status.SCHEDULED and self.match_date > timezone.now()


class MatchChangeHistory(models.Model):
    """История изменений матча"""

    class ChangeType(models.TextChoices):
        DATE_CHANGED = 'date_changed', 'Изменена дата'
        TIME_CHANGED = 'time_changed', 'Изменено время'
        VENUE_CHANGED = 'venue_changed', 'Изменён стадион'
        POSTPONED = 'postponed', 'Матч перенесён'
        CANCELLED = 'cancelled', 'Матч отменён'
        RESCHEDULED = 'rescheduled', 'Матч переназначен'

    class Meta:
        verbose_name = 'История изменений матча'
        verbose_name_plural = 'История изменений матчей'
        ordering = ['-created_at']

    match = models.ForeignKey(
        Match,
        on_delete=models.CASCADE,
        related_name='change_history',
        verbose_name='Матч'
    )

    change_type = models.CharField(
        'Тип изменения',
        max_length=20,
        choices=ChangeType.choices
    )

    old_value = models.TextField('Старое значение', blank=True)
    new_value = models.TextField('Новое значение', blank=True)

    description = models.TextField('Описание', blank=True)

    # Были ли отправлены уведомления об этом изменении
    notifications_sent = models.BooleanField('Уведомления отправлены', default=False)

    created_at = models.DateTimeField('Создано', auto_now_add=True)

    def __str__(self):
        return f"{self.match} - {self.get_change_type_display()}"
