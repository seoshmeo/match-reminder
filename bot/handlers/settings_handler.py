"""
Обработчики настроек уведомлений
"""
import logging

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery

from apps.users.models import TelegramUser, Subscription
from bot.keyboards.settings import (
    get_settings_keyboard,
    get_reminder_days_keyboard,
    REMINDER_DAYS_OPTIONS
)

logger = logging.getLogger(__name__)

router = Router()


@router.message(Command('settings'))
async def cmd_settings(message: Message):
    """Показать настройки"""
    try:
        user = await TelegramUser.objects.aget(telegram_id=message.from_user.id)

        # Проверяем есть ли подписки
        has_subscriptions = await Subscription.objects.filter(
            user=user,
            is_active=True
        ).aexists()

        if not has_subscriptions:
            await message.answer(
                "⚙️ У вас нет активных подписок.\n\n"
                "Сначала подпишитесь на команду: /subscribe"
            )
            return

        keyboard = await get_settings_keyboard(user)
        await message.answer(
            "⚙️ <b>Настройки уведомлений</b>\n\n"
            "Выберите подписку для настройки:",
            reply_markup=keyboard
        )

    except TelegramUser.DoesNotExist:
        await message.answer("Сначала используйте /start для регистрации.")


@router.callback_query(F.data.startswith('settings_sub_'))
async def callback_settings_subscription(callback: CallbackQuery):
    """Настройки для конкретной подписки"""
    subscription_id = int(callback.data.split('_')[2])

    try:
        subscription = await Subscription.objects.select_related('team').aget(id=subscription_id)

        current_days = subscription.reminder_days or []
        current_text = ', '.join(f"{d} дн." for d in sorted(current_days)) if current_days else "не настроено"

        keyboard = await get_reminder_days_keyboard(subscription)

        text = (
            f"⚙️ <b>Настройки для {subscription.team.name}</b>\n\n"
            f"📅 Текущие напоминания: {current_text}\n\n"
            "Выберите за сколько дней до матча напоминать:\n"
            "(можно выбрать несколько)"
        )

        await callback.message.edit_text(text, reply_markup=keyboard)

    except Subscription.DoesNotExist:
        await callback.message.edit_text("❌ Подписка не найдена")

    await callback.answer()


@router.callback_query(F.data.startswith('toggle_day_'))
async def callback_toggle_day(callback: CallbackQuery):
    """Переключение дня напоминания"""
    parts = callback.data.split('_')
    subscription_id = int(parts[2])
    day = int(parts[3])

    try:
        subscription = await Subscription.objects.select_related('team').aget(id=subscription_id)

        current_days = set(subscription.reminder_days or [])

        if day in current_days:
            current_days.remove(day)
        else:
            current_days.add(day)

        subscription.reminder_days = sorted(list(current_days))
        await subscription.asave()

        # Обновляем клавиатуру
        keyboard = await get_reminder_days_keyboard(subscription)

        current_text = ', '.join(f"{d} дн." for d in subscription.reminder_days) if subscription.reminder_days else "не настроено"

        text = (
            f"⚙️ <b>Настройки для {subscription.team.name}</b>\n\n"
            f"📅 Текущие напоминания: {current_text}\n\n"
            "Выберите за сколько дней до матча напоминать:\n"
            "(можно выбрать несколько)"
        )

        await callback.message.edit_text(text, reply_markup=keyboard)
        await callback.answer("✅ Сохранено")

    except Subscription.DoesNotExist:
        await callback.message.edit_text("❌ Подписка не найдена")
        await callback.answer()


@router.callback_query(F.data.startswith('toggle_changes_'))
async def callback_toggle_changes(callback: CallbackQuery):
    """Переключение уведомлений об изменениях"""
    subscription_id = int(callback.data.split('_')[2])

    try:
        subscription = await Subscription.objects.aget(id=subscription_id)
        subscription.notify_on_changes = not subscription.notify_on_changes
        await subscription.asave()

        status = "включены" if subscription.notify_on_changes else "выключены"
        await callback.answer(f"Уведомления об изменениях {status}")

        # Обновляем клавиатуру
        keyboard = await get_reminder_days_keyboard(subscription)
        await callback.message.edit_reply_markup(reply_markup=keyboard)

    except Subscription.DoesNotExist:
        await callback.answer("Подписка не найдена")


@router.callback_query(F.data.startswith('toggle_cancel_'))
async def callback_toggle_cancel(callback: CallbackQuery):
    """Переключение уведомлений об отменах"""
    subscription_id = int(callback.data.split('_')[2])

    try:
        subscription = await Subscription.objects.aget(id=subscription_id)
        subscription.notify_on_cancel = not subscription.notify_on_cancel
        await subscription.asave()

        status = "включены" if subscription.notify_on_cancel else "выключены"
        await callback.answer(f"Уведомления об отменах {status}")

        # Обновляем клавиатуру
        keyboard = await get_reminder_days_keyboard(subscription)
        await callback.message.edit_reply_markup(reply_markup=keyboard)

    except Subscription.DoesNotExist:
        await callback.answer("Подписка не найдена")


@router.callback_query(F.data == 'settings_back')
async def callback_settings_back(callback: CallbackQuery):
    """Вернуться к списку настроек"""
    try:
        user = await TelegramUser.objects.aget(telegram_id=callback.from_user.id)
        keyboard = await get_settings_keyboard(user)

        await callback.message.edit_text(
            "⚙️ <b>Настройки уведомлений</b>\n\n"
            "Выберите подписку для настройки:",
            reply_markup=keyboard
        )

    except TelegramUser.DoesNotExist:
        await callback.message.edit_text("Ошибка. Используйте /start")

    await callback.answer()
