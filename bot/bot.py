"""
Telegram бот - основной модуль
"""
import logging

from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties

from django.conf import settings

logger = logging.getLogger(__name__)

# Dispatcher
dp = Dispatcher()


def create_bot() -> Bot:
    """Создание экземпляра бота"""
    return Bot(
        token=settings.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )


def setup_handlers():
    """Регистрация обработчиков"""
    from bot.handlers import start, subscribe, matches, settings_handler

    dp.include_router(start.router)
    dp.include_router(subscribe.router)
    dp.include_router(matches.router)
    dp.include_router(settings_handler.router)

    logger.info("Bot handlers registered")


def setup_middlewares():
    """Настройка middleware"""
    from bot.middlewares.auth import AuthMiddleware

    dp.message.middleware(AuthMiddleware())
    dp.callback_query.middleware(AuthMiddleware())

    logger.info("Bot middlewares registered")
