"""
Сервис синхронизации и управления матчами
"""
import logging
from datetime import datetime, timedelta
from typing import Optional

from django.db import transaction
from django.utils import timezone

from apps.matches.models import Team, Match, MatchChangeHistory
from scrapers.base import MatchData

logger = logging.getLogger(__name__)


class MatchService:
    """Сервис для работы с матчами"""

    # Маппинг названий команд из разных источников
    TEAM_NAME_ALIASES = {
        'psg': [
            'Paris Saint-Germain',
            'Paris Saint-Germain FC',
            'PSG',
            'Paris SG',
            'Paris Saint Germain',
        ],
        'barcelona': [
            'FC Barcelona',
            'Barcelona',
            'Barça',
            'Barca',
            'FCB',
        ],
    }

    def __init__(self):
        self._team_cache: dict[str, Team] = {}

    def get_team_by_name(self, name: str) -> Optional[Team]:
        """Найти команду по названию (с учётом алиасов)"""
        # Сначала ищем в кэше
        name_lower = name.lower().strip()

        for team_key, aliases in self.TEAM_NAME_ALIASES.items():
            aliases_lower = [a.lower() for a in aliases]
            if name_lower in aliases_lower or name_lower == team_key:
                if team_key in self._team_cache:
                    return self._team_cache[team_key]

                # Ищем в базе
                team = Team.objects.filter(
                    name__iexact=aliases[0]
                ).first()

                if team:
                    self._team_cache[team_key] = team
                    return team

        return None

    def is_tracked_team(self, name: str) -> bool:
        """Проверить, отслеживается ли команда"""
        return self.get_team_by_name(name) is not None

    @transaction.atomic
    def sync_match(self, match_data: MatchData) -> tuple[Match, list[MatchChangeHistory]]:
        """
        Синхронизировать матч с базой данных

        Возвращает:
            tuple[Match, list[MatchChangeHistory]]: Матч и список изменений
        """
        # Определяем команды
        home_team = self.get_team_by_name(match_data.home_team)
        away_team = self.get_team_by_name(match_data.away_team)

        # Проверяем что хотя бы одна команда отслеживается
        if not home_team and not away_team:
            logger.debug(f"Neither team is tracked: {match_data.home_team} vs {match_data.away_team}")
            return None, []

        # Если команда не найдена, но это известная команда - это ошибка данных
        # Пропускаем матч где обе команды неизвестны
        if not home_team:
            home_team = self._get_or_create_external_team(match_data.home_team)
        if not away_team:
            away_team = self._get_or_create_external_team(match_data.away_team)

        # Ищем существующий матч
        existing_match = None
        if match_data.external_id:
            existing_match = Match.objects.filter(
                external_id=match_data.external_id,
                source=match_data.source.value
            ).first()

        # Или по комбинации команд + дата (с допуском в 24 часа)
        if not existing_match:
            date_from = match_data.match_date - timedelta(hours=24)
            date_to = match_data.match_date + timedelta(hours=24)
            existing_match = Match.objects.filter(
                home_team=home_team,
                away_team=away_team,
                match_date__range=(date_from, date_to)
            ).first()

        changes = []

        if existing_match:
            # Обновляем существующий матч
            changes = self._detect_and_record_changes(existing_match, match_data)
            self._update_match(existing_match, match_data)
            return existing_match, changes
        else:
            # Создаём новый матч
            match = Match.objects.create(
                home_team=home_team,
                away_team=away_team,
                match_date=match_data.match_date,
                competition=match_data.competition,
                venue=match_data.venue,
                status=match_data.status,
                external_id=match_data.external_id,
                source=match_data.source.value,
                home_score=match_data.home_score,
                away_score=match_data.away_score,
            )
            logger.info(f"Created new match: {match}")
            return match, []

    def _get_or_create_external_team(self, name: str) -> Team:
        """Создать запись для внешней команды (не ПСЖ/Барса)"""
        team, created = Team.objects.get_or_create(
            name=name,
            defaults={
                'name_en': name,
                'short_name': name[:3].upper(),
            }
        )
        if created:
            logger.info(f"Created external team: {name}")
        return team

    def _detect_and_record_changes(
        self,
        match: Match,
        new_data: MatchData
    ) -> list[MatchChangeHistory]:
        """Обнаружить и записать изменения"""
        changes = []

        # Проверка изменения даты/времени
        if match.match_date != new_data.match_date:
            # Определяем тип изменения
            old_date = match.match_date.date()
            new_date = new_data.match_date.date()

            if old_date != new_date:
                change_type = MatchChangeHistory.ChangeType.DATE_CHANGED
                description = f"Дата изменена с {old_date} на {new_date}"
            else:
                change_type = MatchChangeHistory.ChangeType.TIME_CHANGED
                old_time = match.match_date.strftime('%H:%M')
                new_time = new_data.match_date.strftime('%H:%M')
                description = f"Время изменено с {old_time} на {new_time}"

            change = MatchChangeHistory.objects.create(
                match=match,
                change_type=change_type,
                old_value=str(match.match_date),
                new_value=str(new_data.match_date),
                description=description,
            )
            changes.append(change)
            match.has_changes = True

        # Проверка изменения стадиона
        if match.venue and new_data.venue and match.venue != new_data.venue:
            change = MatchChangeHistory.objects.create(
                match=match,
                change_type=MatchChangeHistory.ChangeType.VENUE_CHANGED,
                old_value=match.venue,
                new_value=new_data.venue,
                description=f"Стадион изменён с {match.venue} на {new_data.venue}",
            )
            changes.append(change)
            match.has_changes = True

        # Проверка статуса
        if match.status != new_data.status:
            if new_data.status == 'postponed':
                change_type = MatchChangeHistory.ChangeType.POSTPONED
                description = "Матч перенесён"
            elif new_data.status == 'cancelled':
                change_type = MatchChangeHistory.ChangeType.CANCELLED
                description = "Матч отменён"
            elif match.status == 'postponed' and new_data.status == 'scheduled':
                change_type = MatchChangeHistory.ChangeType.RESCHEDULED
                description = "Матч переназначен"
            else:
                change_type = None

            if change_type:
                change = MatchChangeHistory.objects.create(
                    match=match,
                    change_type=change_type,
                    old_value=match.status,
                    new_value=new_data.status,
                    description=description,
                )
                changes.append(change)
                match.has_changes = True

        if changes:
            logger.info(f"Detected {len(changes)} changes for match {match}")

        return changes

    def _update_match(self, match: Match, new_data: MatchData):
        """Обновить данные матча"""
        match.match_date = new_data.match_date
        match.competition = new_data.competition or match.competition
        match.venue = new_data.venue or match.venue
        match.status = new_data.status
        match.home_score = new_data.home_score
        match.away_score = new_data.away_score
        match.save()

    def get_upcoming_matches(
        self,
        team: Optional[Team] = None,
        days: int = 30
    ) -> list[Match]:
        """Получить предстоящие матчи"""
        now = timezone.now()
        end_date = now + timedelta(days=days)

        queryset = Match.objects.filter(
            match_date__gte=now,
            match_date__lte=end_date,
            status__in=[Match.Status.SCHEDULED, Match.Status.POSTPONED],
        ).select_related('home_team', 'away_team')

        if team:
            queryset = queryset.filter(
                models.Q(home_team=team) | models.Q(away_team=team)
            )

        return list(queryset.order_by('match_date'))

    def handle_cancelled_match(self, match: Match) -> MatchChangeHistory:
        """
        Обработка отменённого матча

        1. Меняем статус на cancelled
        2. Создаём запись в истории
        3. Возвращаем изменение для уведомлений
        """
        if match.status == Match.Status.CANCELLED:
            return None

        old_status = match.status
        match.status = Match.Status.CANCELLED
        match.has_changes = True
        match.save()

        change = MatchChangeHistory.objects.create(
            match=match,
            change_type=MatchChangeHistory.ChangeType.CANCELLED,
            old_value=old_status,
            new_value=Match.Status.CANCELLED,
            description="Матч отменён",
        )

        logger.info(f"Match cancelled: {match}")
        return change
