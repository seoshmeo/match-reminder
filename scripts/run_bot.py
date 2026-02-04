#!/usr/bin/env python
"""
Скрипт запуска Telegram бота
"""
import asyncio
import logging
import os
import sys

# Добавляем путь к проекту
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Настройка Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

import django
django.setup()

from bot.bot import create_bot, dp, setup_handlers, setup_middlewares

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def main():
    """Основная функция запуска бота"""
    logger.info("Starting Match Reminder Bot...")

    # Настройка обработчиков и middleware
    setup_handlers()
    setup_middlewares()

    # Создание бота
    bot = create_bot()

    try:
        # Удаляем webhook если был установлен
        await bot.delete_webhook(drop_pending_updates=True)

        logger.info("Bot started successfully!")

        # Запускаем polling
        await dp.start_polling(bot)

    finally:
        await bot.session.close()
        logger.info("Bot stopped")


if __name__ == '__main__':
    asyncio.run(main())
