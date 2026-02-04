"""
Клиент для football-data.org API

Документация: https://www.football-data.org/documentation/quickstart
Бесплатный план: 10 запросов в минуту
"""
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional

import httpx

from .base import BaseDataFetcher, MatchData, DataSource

logger = logging.getLogger(__name__)


# ID команд в football-data.org
TEAM_IDS = {
    'psg': 524,       # Paris Saint-Germain
    'barcelona': 81,  # FC Barcelona
}

# Маппинг статусов API -> наши статусы
STATUS_MAP = {
    'SCHEDULED': 'scheduled',
    'TIMED': 'scheduled',
    'LIVE': 'in_play',
    'IN_PLAY': 'in_play',
    'PAUSED': 'in_play',
    'FINISHED': 'finished',
    'POSTPONED': 'postponed',
    'CANCELLED': 'cancelled',
    'SUSPENDED': 'postponed',
    'AWARDED': 'finished',
}


class FootballDataClient(BaseDataFetcher):
    """Клиент для football-data.org API"""

    BASE_URL = 'https://api.football-data.org/v4'

    def __init__(self, api_key: str):
        self.api_key = api_key
        self._client: Optional[httpx.AsyncClient] = None
        self._rate_limit_remaining = 10
        self._rate_limit_reset: Optional[datetime] = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                headers={
                    'X-Auth-Token': self.api_key,
                },
                timeout=30.0
            )
        return self._client

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    async def _request(self, endpoint: str, params: Optional[dict] = None) -> dict:
        """Выполнить запрос к API с учётом rate limiting"""
        client = await self._get_client()

        # Ждём если достигли лимита
        if self._rate_limit_remaining <= 0 and self._rate_limit_reset:
            wait_time = (self._rate_limit_reset - datetime.now()).total_seconds()
            if wait_time > 0:
                logger.info(f"Rate limit reached, waiting {wait_time:.1f}s")
                await asyncio.sleep(wait_time)

        url = f"{self.BASE_URL}{endpoint}"
        response = await client.get(url, params=params)

        # Обновляем информацию о rate limit
        self._rate_limit_remaining = int(
            response.headers.get('X-Requests-Available-Minute', 10)
        )
        if 'X-RequestCounter-Reset' in response.headers:
            reset_seconds = int(response.headers['X-RequestCounter-Reset'])
            self._rate_limit_reset = datetime.now() + timedelta(seconds=reset_seconds)

        response.raise_for_status()
        return response.json()

    async def health_check(self) -> bool:
        """Проверка доступности API"""
        try:
            await self._request('/competitions')
            return True
        except Exception as e:
            logger.error(f"API health check failed: {e}")
            return False

    async def fetch_matches(self, team_id: str) -> list[MatchData]:
        """
        Получить список предстоящих матчей для команды

        Args:
            team_id: Идентификатор команды ('psg' или 'barcelona')
        """
        football_data_id = TEAM_IDS.get(team_id.lower())
        if not football_data_id:
            logger.error(f"Unknown team: {team_id}")
            return []

        try:
            # Получаем матчи на ближайшие 90 дней
            data = await self._request(
                f'/teams/{football_data_id}/matches',
                params={
                    'status': 'SCHEDULED,TIMED,POSTPONED',
                    'dateFrom': datetime.now().strftime('%Y-%m-%d'),
                    'dateTo': (datetime.now() + timedelta(days=90)).strftime('%Y-%m-%d'),
                }
            )

            matches = []
            for match in data.get('matches', []):
                match_data = self._parse_match(match)
                if match_data:
                    matches.append(match_data)

            logger.info(f"Fetched {len(matches)} matches for {team_id}")
            return matches

        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error fetching matches for {team_id}: {e}")
            return []
        except Exception as e:
            logger.error(f"Error fetching matches for {team_id}: {e}")
            return []

    def _parse_match(self, data: dict) -> Optional[MatchData]:
        """Парсинг данных матча из API"""
        try:
            home_team = data.get('homeTeam', {}).get('name', '')
            away_team = data.get('awayTeam', {}).get('name', '')

            if not home_team or not away_team:
                return None

            # Парсим дату
            utc_date = data.get('utcDate')
            if not utc_date:
                return None

            match_date = datetime.fromisoformat(utc_date.replace('Z', '+00:00'))

            # Статус
            api_status = data.get('status', 'SCHEDULED')
            status = STATUS_MAP.get(api_status, 'scheduled')

            # Результат
            score = data.get('score', {}).get('fullTime', {})
            home_score = score.get('home')
            away_score = score.get('away')

            return MatchData(
                home_team=home_team,
                away_team=away_team,
                match_date=match_date,
                competition=data.get('competition', {}).get('name', ''),
                venue=data.get('venue', ''),
                status=status,
                external_id=str(data.get('id', '')),
                source=DataSource.API,
                home_score=home_score,
                away_score=away_score,
            )

        except Exception as e:
            logger.error(f"Error parsing match data: {e}")
            return None

    async def fetch_all_tracked_teams(self) -> dict[str, list[MatchData]]:
        """Получить матчи для всех отслеживаемых команд"""
        results = {}
        for team_id in TEAM_IDS:
            matches = await self.fetch_matches(team_id)
            results[team_id] = matches
            # Небольшая задержка между запросами для соблюдения rate limit
            await asyncio.sleep(0.5)
        return results
