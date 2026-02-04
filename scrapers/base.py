from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional


class DataSource(Enum):
    API = 'api'
    PSG_SITE = 'psg_site'
    BARCA_SITE = 'barca_site'


@dataclass
class MatchData:
    """Унифицированный формат данных о матче"""
    home_team: str
    away_team: str
    match_date: datetime
    competition: str = ''
    venue: str = ''
    status: str = 'scheduled'
    external_id: str = ''
    source: DataSource = DataSource.API

    # Результат (опционально)
    home_score: Optional[int] = None
    away_score: Optional[int] = None


class BaseDataFetcher(ABC):
    """Базовый класс для получения данных о матчах"""

    @abstractmethod
    async def fetch_matches(self, team_id: str) -> list[MatchData]:
        """Получить список матчей для команды"""
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """Проверка доступности источника"""
        pass
