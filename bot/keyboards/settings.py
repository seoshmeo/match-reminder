"""
Клавиатуры для настроек
"""
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

from apps.users.models import TelegramUser, Subscription

# Опции дней для напоминаний
REMINDER_DAYS_OPTIONS = [1, 2, 3, 5, 7]


async def get_settings_keyboard(user: TelegramUser) -> InlineKeyboardMarkup:
    """Клавиатура списка подписок для настройки"""
    buttons = []

    async for subscription in Subscription.objects.filter(
        user=user,
        is_active=True
    ).select_related('team'):
        buttons.append([
            InlineKeyboardButton(
                text=f"⚙️ {subscription.team.name}",
                callback_data=f"settings_sub_{subscription.id}"
            )
        ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


async def get_reminder_days_keyboard(subscription: Subscription) -> InlineKeyboardMarkup:
    """Клавиатура выбора дней напоминания"""
    current_days = set(subscription.reminder_days or [])
    buttons = []

    # Кнопки выбора дней
    row = []
    for day in REMINDER_DAYS_OPTIONS:
        emoji = "✅" if day in current_days else "⬜"
        row.append(
            InlineKeyboardButton(
                text=f"{emoji} {day} дн.",
                callback_data=f"toggle_day_{subscription.id}_{day}"
            )
        )
        if len(row) == 3:
            buttons.append(row)
            row = []

    if row:
        buttons.append(row)

    # Разделитель
    buttons.append([
        InlineKeyboardButton(
            text="━━━━━━━━━━━━",
            callback_data="noop"
        )
    ])

    # Настройки уведомлений об изменениях
    changes_emoji = "✅" if subscription.notify_on_changes else "⬜"
    buttons.append([
        InlineKeyboardButton(
            text=f"{changes_emoji} Уведомлять об изменениях",
            callback_data=f"toggle_changes_{subscription.id}"
        )
    ])

    # Настройки уведомлений об отменах
    cancel_emoji = "✅" if subscription.notify_on_cancel else "⬜"
    buttons.append([
        InlineKeyboardButton(
            text=f"{cancel_emoji} Уведомлять об отменах",
            callback_data=f"toggle_cancel_{subscription.id}"
        )
    ])

    # Кнопка назад
    buttons.append([
        InlineKeyboardButton(
            text="◀️ Назад",
            callback_data="settings_back"
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)
