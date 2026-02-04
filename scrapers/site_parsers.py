"""
Парсеры официальных сайтов команд (резервный источник данных)

PSG: https://www.psg.fr/
Barcelona: https://www.fcbarcelona.com/
"""
import logging
import re
from datetime import datetime
from typing import Optional

import httpx
from bs4 import BeautifulSoup

from .base import BaseDataFetcher, MatchData, DataSource

logger = logging.getLogger(__name__)


class PSGSiteParser(BaseDataFetcher):
    """Парсер официального сайта ПСЖ"""

    BASE_URL = 'https://www.psg.fr'
    CALENDAR_URL = f'{BASE_URL}/en/matches'

    def __init__(self):
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                headers={
                    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
                                  'AppleWebKit/537.36 (KHTML, like Gecko) '
                                  'Chrome/120.0.0.0 Safari/537.36',
                    'Accept-Language': 'en-US,en;q=0.9',
                },
                timeout=30.0,
                follow_redirects=True
            )
        return self._client

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    async def health_check(self) -> bool:
        try:
            client = await self._get_client()
            response = await client.get(self.BASE_URL)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"PSG site health check failed: {e}")
            return False

    async def fetch_matches(self, team_id: str = 'psg') -> list[MatchData]:
        """Парсинг расписания матчей с сайта ПСЖ"""
        try:
            client = await self._get_client()
            response = await client.get(self.CALENDAR_URL)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'lxml')
            matches = []

            # Ищем блоки с матчами
            # Структура сайта может меняться, это примерная реализация
            match_elements = soup.select('.match-card, .fixture-item, [data-match]')

            for elem in match_elements:
                match_data = self._parse_match_element(elem)
                if match_data:
                    matches.append(match_data)

            logger.info(f"Parsed {len(matches)} matches from PSG site")
            return matches

        except Exception as e:
            logger.error(f"Error parsing PSG site: {e}")
            return []

    def _parse_match_element(self, elem) -> Optional[MatchData]:
        """Парсинг одного элемента матча"""
        try:
            # Пример парсинга - структура зависит от реального HTML
            home_team = elem.select_one('.home-team, .team-home')
            away_team = elem.select_one('.away-team, .team-away')
            date_elem = elem.select_one('.match-date, [data-date], time')
            competition = elem.select_one('.competition, .league')

            if not home_team or not away_team:
                return None

            home_name = home_team.get_text(strip=True)
            away_name = away_team.get_text(strip=True)

            # Парсинг даты
            match_date = None
            if date_elem:
                date_str = date_elem.get('datetime') or date_elem.get_text(strip=True)
                match_date = self._parse_date(date_str)

            if not match_date:
                return None

            return MatchData(
                home_team=home_name,
                away_team=away_name,
                match_date=match_date,
                competition=competition.get_text(strip=True) if competition else '',
                source=DataSource.PSG_SITE,
            )

        except Exception as e:
            logger.debug(f"Could not parse match element: {e}")
            return None

    def _parse_date(self, date_str: str) -> Optional[datetime]:
        """Парсинг даты из различных форматов"""
        formats = [
            '%Y-%m-%dT%H:%M:%S',
            '%Y-%m-%d %H:%M',
            '%d/%m/%Y %H:%M',
            '%d %B %Y %H:%M',
        ]

        for fmt in formats:
            try:
                return datetime.strptime(date_str.strip(), fmt)
            except ValueError:
                continue

        # Попытка парсинга ISO формата
        try:
            return datetime.fromisoformat(date_str.replace('Z', '+00:00'))
        except ValueError:
            pass

        return None


class BarcelonaSiteParser(BaseDataFetcher):
    """Парсер официального сайта Барселоны"""

    BASE_URL = 'https://www.fcbarcelona.com'
    CALENDAR_URL = f'{BASE_URL}/en/football/first-team/schedule'

    def __init__(self):
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                headers={
                    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
                                  'AppleWebKit/537.36 (KHTML, like Gecko) '
                                  'Chrome/120.0.0.0 Safari/537.36',
                    'Accept-Language': 'en-US,en;q=0.9',
                },
                timeout=30.0,
                follow_redirects=True
            )
        return self._client

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    async def health_check(self) -> bool:
        try:
            client = await self._get_client()
            response = await client.get(self.BASE_URL)
            return response.status_code == 200
        except Exception as e:
            logger.error(f"Barcelona site health check failed: {e}")
            return False

    async def fetch_matches(self, team_id: str = 'barcelona') -> list[MatchData]:
        """Парсинг расписания матчей с сайта Барселоны"""
        try:
            client = await self._get_client()
            response = await client.get(self.CALENDAR_URL)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'lxml')
            matches = []

            # Поиск элементов матчей
            match_elements = soup.select('.match-card, .schedule-item, [data-fixture]')

            for elem in match_elements:
                match_data = self._parse_match_element(elem)
                if match_data:
                    matches.append(match_data)

            logger.info(f"Parsed {len(matches)} matches from Barcelona site")
            return matches

        except Exception as e:
            logger.error(f"Error parsing Barcelona site: {e}")
            return []

    def _parse_match_element(self, elem) -> Optional[MatchData]:
        """Парсинг одного элемента матча"""
        try:
            home_team = elem.select_one('.home-team, .local-team')
            away_team = elem.select_one('.away-team, .visitor-team')
            date_elem = elem.select_one('.date, [datetime], time')
            venue = elem.select_one('.venue, .stadium')
            competition = elem.select_one('.competition, .tournament')

            if not home_team or not away_team:
                return None

            home_name = home_team.get_text(strip=True)
            away_name = away_team.get_text(strip=True)

            # Парсинг даты
            match_date = None
            if date_elem:
                date_str = date_elem.get('datetime') or date_elem.get_text(strip=True)
                match_date = self._parse_date(date_str)

            if not match_date:
                return None

            return MatchData(
                home_team=home_name,
                away_team=away_name,
                match_date=match_date,
                competition=competition.get_text(strip=True) if competition else '',
                venue=venue.get_text(strip=True) if venue else '',
                source=DataSource.BARCA_SITE,
            )

        except Exception as e:
            logger.debug(f"Could not parse match element: {e}")
            return None

    def _parse_date(self, date_str: str) -> Optional[datetime]:
        """Парсинг даты из различных форматов"""
        formats = [
            '%Y-%m-%dT%H:%M:%S',
            '%Y-%m-%d %H:%M',
            '%d/%m/%Y %H:%M',
            '%d %B %Y %H:%M',
        ]

        for fmt in formats:
            try:
                return datetime.strptime(date_str.strip(), fmt)
            except ValueError:
                continue

        try:
            return datetime.fromisoformat(date_str.replace('Z', '+00:00'))
        except ValueError:
            pass

        return None
