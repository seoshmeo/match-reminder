"""
Обработчики просмотра матчей
"""
import logging
from datetime import timedelta

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from django.utils import timezone

from apps.matches.models import Match

logger = logging.getLogger(__name__)

router = Router()


@router.message(Command('matches'))
async def cmd_matches(message: Message):
    """Показать предстоящие матчи"""
    now = timezone.now()
    end_date = now + timedelta(days=30)

    matches = []
    async for match in Match.objects.filter(
        match_date__gte=now,
        match_date__lte=end_date,
        status__in=[Match.Status.SCHEDULED, Match.Status.POSTPONED],
    ).select_related('home_team', 'away_team').order_by('match_date')[:10]:
        matches.append(match)

    if not matches:
        await message.answer("📅 Нет предстоящих матчей в ближайшие 30 дней.")
        return

    text = "📅 <b>Предстоящие матчи:</b>\n\n"

    for match in matches:
        date_str = match.match_date.strftime('%d.%m.%Y %H:%M')
        status_emoji = "⏸" if match.status == Match.Status.POSTPONED else "⚽"

        text += f"{status_emoji} <b>{match.home_team.name}</b> vs <b>{match.away_team.name}</b>\n"
        text += f"   📅 {date_str}\n"

        if match.competition:
            text += f"   🏆 {match.competition}\n"

        if match.status == Match.Status.POSTPONED:
            text += "   ⚠️ <i>Матч перенесён</i>\n"

        if match.has_changes:
            text += "   📝 <i>Было изменение в расписании</i>\n"

        text += "\n"

    await message.answer(text)


@router.message(Command('nextmatch'))
async def cmd_nextmatch(message: Message):
    """Показать ближайший матч"""
    now = timezone.now()

    match = await Match.objects.filter(
        match_date__gte=now,
        status=Match.Status.SCHEDULED,
    ).select_related('home_team', 'away_team').order_by('match_date').afirst()

    if not match:
        await message.answer("📅 Нет запланированных матчей.")
        return

    date_str = match.match_date.strftime('%d.%m.%Y в %H:%M')

    # Считаем время до матча
    delta = match.match_date - now
    days = delta.days
    hours = delta.seconds // 3600

    if days > 0:
        time_until = f"{days} дн. {hours} ч."
    else:
        time_until = f"{hours} ч."

    text = (
        f"⚽ <b>Ближайший матч:</b>\n\n"
        f"🏟 <b>{match.home_team.name}</b> vs <b>{match.away_team.name}</b>\n"
        f"📅 {date_str}\n"
        f"⏱ Через {time_until}\n"
    )

    if match.competition:
        text += f"🏆 {match.competition}\n"

    if match.venue:
        text += f"📍 {match.venue}\n"

    await message.answer(text)
