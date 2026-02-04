"""
Management command для инициализации команд
"""
from django.core.management.base import BaseCommand

from apps.matches.models import Team


class Command(BaseCommand):
    help = 'Инициализация команд ПСЖ и Барселона'

    def handle(self, *args, **options):
        teams_data = [
            {
                'name': 'Paris Saint-Germain',
                'name_en': 'Paris Saint-Germain',
                'short_name': 'PSG',
                'football_data_id': 524,
                'official_site_url': 'https://www.psg.fr',
                'logo_url': 'https://crests.football-data.org/524.png',
            },
            {
                'name': 'FC Barcelona',
                'name_en': 'FC Barcelona',
                'short_name': 'BAR',
                'football_data_id': 81,
                'official_site_url': 'https://www.fcbarcelona.com',
                'logo_url': 'https://crests.football-data.org/81.png',
            },
        ]

        for team_data in teams_data:
            team, created = Team.objects.update_or_create(
                football_data_id=team_data['football_data_id'],
                defaults=team_data
            )

            if created:
                self.stdout.write(
                    self.style.SUCCESS(f'Создана команда: {team.name}')
                )
            else:
                self.stdout.write(
                    self.style.WARNING(f'Обновлена команда: {team.name}')
                )

        self.stdout.write(
            self.style.SUCCESS('Инициализация команд завершена!')
        )
