"""
Обработчик команды /start и /help
"""
import logging

from aiogram import Router
from aiogram.filters import CommandStart, Command
from aiogram.types import Message

from apps.users.models import TelegramUser

logger = logging.getLogger(__name__)

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message):
    """Обработка команды /start"""
    telegram_user = message.from_user

    # Создаём или обновляем пользователя
    user, created = await TelegramUser.objects.aupdate_or_create(
        telegram_id=telegram_user.id,
        defaults={
            'username': telegram_user.username or '',
            'first_name': telegram_user.first_name or '',
            'last_name': telegram_user.last_name or '',
            'language_code': telegram_user.language_code or 'ru',
            'is_active': True,
        }
    )

    if created:
        logger.info(f"New user registered: {user}")
        welcome_text = (
            f"👋 Привет, {telegram_user.first_name}!\n\n"
            "Я бот для напоминаний о матчах ПСЖ и Барселоны.\n\n"
            "🔔 Подпишитесь на команды и получайте уведомления о предстоящих матчах!\n\n"
            "Используйте /help для списка команд."
        )
    else:
        welcome_text = (
            f"👋 С возвращением, {telegram_user.first_name}!\n\n"
            "Используйте /help для списка команд."
        )

    await message.answer(welcome_text)


@router.message(Command('help'))
async def cmd_help(message: Message):
    """Обработка команды /help"""
    help_text = (
        "📚 <b>Доступные команды:</b>\n\n"
        "/start - Начать работу с ботом\n"
        "/subscribe - Подписаться на команду\n"
        "/unsubscribe - Отписаться от команды\n"
        "/matches - Предстоящие матчи\n"
        "/settings - Настройки уведомлений\n"
        "/mystatus - Ваши подписки\n"
        "/help - Эта справка\n\n"
        "🔔 Бот отслеживает матчи:\n"
        "• Paris Saint-Germain (ПСЖ)\n"
        "• FC Barcelona (Барселона)"
    )

    await message.answer(help_text)
