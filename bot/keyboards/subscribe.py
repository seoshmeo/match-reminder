"""
Клавиатуры для подписки/отписки
"""
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

from apps.matches.models import Team
from apps.users.models import TelegramUser, Subscription


async def get_teams_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура выбора команды для подписки"""
    buttons = []

    async for team in Team.objects.all():
        buttons.append([
            InlineKeyboardButton(
                text=f"⚽ {team.name}",
                callback_data=f"subscribe_{team.id}"
            )
        ])

    # Кнопка подписки на все команды
    buttons.append([
        InlineKeyboardButton(
            text="🔔 Подписаться на все",
            callback_data="subscribe_all"
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


async def get_unsubscribe_keyboard(user: TelegramUser) -> InlineKeyboardMarkup | None:
    """Клавиатура для отписки от команд"""
    buttons = []

    async for subscription in Subscription.objects.filter(
        user=user,
        is_active=True
    ).select_related('team'):
        buttons.append([
            InlineKeyboardButton(
                text=f"🔕 {subscription.team.name}",
                callback_data=f"unsubscribe_{subscription.team.id}"
            )
        ])

    if not buttons:
        return None

    return InlineKeyboardMarkup(inline_keyboard=buttons)
