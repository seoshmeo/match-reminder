"""
Обработчики подписки/отписки на команды
"""
import logging

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery

from apps.users.models import TelegramUser, Subscription
from apps.matches.models import Team
from bot.keyboards.subscribe import get_teams_keyboard, get_unsubscribe_keyboard

logger = logging.getLogger(__name__)

router = Router()


@router.message(Command('subscribe'))
async def cmd_subscribe(message: Message):
    """Показать меню подписки"""
    keyboard = await get_teams_keyboard()

    await message.answer(
        "⚽ Выберите команду для подписки:\n\n"
        "Вы будете получать напоминания о всех матчах выбранной команды.",
        reply_markup=keyboard
    )


@router.callback_query(F.data.startswith('subscribe_'))
async def callback_subscribe(callback: CallbackQuery):
    """Обработка подписки на команду"""
    team_id = int(callback.data.split('_')[1])

    try:
        team = await Team.objects.aget(id=team_id)
        user = await TelegramUser.objects.aget(telegram_id=callback.from_user.id)

        # Создаём или активируем подписку
        subscription, created = await Subscription.objects.aupdate_or_create(
            user=user,
            team=team,
            defaults={
                'is_active': True,
            }
        )

        if created:
            text = f"✅ Вы подписались на {team.name}!\n\nТеперь вы будете получать напоминания о матчах."
        else:
            subscription.is_active = True
            await subscription.asave()
            text = f"✅ Подписка на {team.name} активирована!"

        logger.info(f"User {user} subscribed to {team}")

    except Team.DoesNotExist:
        text = "❌ Команда не найдена"
    except Exception as e:
        logger.error(f"Error subscribing: {e}")
        text = "❌ Произошла ошибка. Попробуйте позже."

    await callback.message.edit_text(text)
    await callback.answer()


@router.message(Command('unsubscribe'))
async def cmd_unsubscribe(message: Message):
    """Показать меню отписки"""
    try:
        user = await TelegramUser.objects.aget(telegram_id=message.from_user.id)
        keyboard = await get_unsubscribe_keyboard(user)

        if keyboard:
            await message.answer(
                "🔕 Выберите команду для отписки:",
                reply_markup=keyboard
            )
        else:
            await message.answer("У вас нет активных подписок.")

    except TelegramUser.DoesNotExist:
        await message.answer("Сначала используйте /start для регистрации.")


@router.callback_query(F.data.startswith('unsubscribe_'))
async def callback_unsubscribe(callback: CallbackQuery):
    """Обработка отписки от команды"""
    team_id = int(callback.data.split('_')[1])

    try:
        user = await TelegramUser.objects.aget(telegram_id=callback.from_user.id)
        subscription = await Subscription.objects.select_related('team').aget(
            user=user,
            team_id=team_id
        )

        team_name = subscription.team.name
        subscription.is_active = False
        await subscription.asave()

        text = f"🔕 Вы отписались от {team_name}"
        logger.info(f"User {user} unsubscribed from {team_name}")

    except Subscription.DoesNotExist:
        text = "❌ Подписка не найдена"
    except Exception as e:
        logger.error(f"Error unsubscribing: {e}")
        text = "❌ Произошла ошибка. Попробуйте позже."

    await callback.message.edit_text(text)
    await callback.answer()


@router.message(Command('mystatus'))
async def cmd_mystatus(message: Message):
    """Показать статус подписок пользователя"""
    try:
        user = await TelegramUser.objects.aget(telegram_id=message.from_user.id)

        subscriptions = []
        async for sub in Subscription.objects.filter(
            user=user,
            is_active=True
        ).select_related('team'):
            days = ', '.join(f"{d}д" for d in sorted(sub.reminder_days)) if sub.reminder_days else "не настроено"
            subscriptions.append(f"• {sub.team.name} (напоминания: {days})")

        if subscriptions:
            text = "📋 <b>Ваши подписки:</b>\n\n" + "\n".join(subscriptions)
            text += "\n\nИспользуйте /settings для настройки напоминаний."
        else:
            text = "У вас нет активных подписок.\n\nИспользуйте /subscribe чтобы подписаться на команду."

    except TelegramUser.DoesNotExist:
        text = "Сначала используйте /start для регистрации."

    await message.answer(text)
