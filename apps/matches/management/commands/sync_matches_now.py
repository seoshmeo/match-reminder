"""
Management command для ручной синхронизации матчей
"""
import asyncio

from django.core.management.base import BaseCommand
from django.conf import settings

from apps.matches.services import MatchService
from apps.notifications.services import NotificationService
from apps.matches.models import MatchChangeHistory
from scrapers import FootballDataClient


class Command(BaseCommand):
    help = 'Синхронизация матчей из API'

    def add_arguments(self, parser):
        parser.add_argument(
            '--team',
            type=str,
            help='Синхронизировать только одну команду (psg или barcelona)',
        )

    def handle(self, *args, **options):
        api_key = settings.FOOTBALL_DATA_API_KEY

        if not api_key:
            self.stdout.write(
                self.style.ERROR('FOOTBALL_DATA_API_KEY не настроен в .env')
            )
            return

        team = options.get('team')
        asyncio.run(self._sync_matches(api_key, team))

    async def _sync_matches(self, api_key: str, team: str = None):
        client = FootballDataClient(api_key)
        match_service = MatchService()
        notification_service = NotificationService()

        try:
            if team:
                all_matches = {team: await client.fetch_matches(team)}
            else:
                all_matches = await client.fetch_all_tracked_teams()

            total_created = 0
            total_updated = 0
            total_changes = 0

            for team_id, matches in all_matches.items():
                self.stdout.write(f"\nОбработка {team_id}: {len(matches)} матчей")

                for match_data in matches:
                    match, changes = match_service.sync_match(match_data)

                    if match:
                        if not changes:
                            # Проверяем новый это матч или существующий
                            if match._state.adding:
                                total_created += 1
                            else:
                                total_updated += 1
                        else:
                            total_changes += len(changes)
                            for change in changes:
                                self.stdout.write(
                                    self.style.WARNING(
                                        f"  Изменение: {match} - {change.get_change_type_display()}"
                                    )
                                )

            self.stdout.write(
                self.style.SUCCESS(
                    f"\nСинхронизация завершена:\n"
                    f"  Создано матчей: {total_created}\n"
                    f"  Обновлено матчей: {total_updated}\n"
                    f"  Обнаружено изменений: {total_changes}"
                )
            )

        finally:
            await client.close()
