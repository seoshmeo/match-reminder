"""
Middleware для авторизации пользователей
"""
import logging
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery, TelegramObject

from apps.users.models import TelegramUser

logger = logging.getLogger(__name__)


class AuthMiddleware(BaseMiddleware):
    """Middleware для проверки и регистрации пользователей"""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        # Получаем пользователя из события
        if isinstance(event, Message):
            telegram_user = event.from_user
        elif isinstance(event, CallbackQuery):
            telegram_user = event.from_user
        else:
            return await handler(event, data)

        if not telegram_user:
            return await handler(event, data)

        # Проверяем блокировку
        try:
            user = await TelegramUser.objects.aget(telegram_id=telegram_user.id)

            if user.is_blocked:
                logger.warning(f"Blocked user tried to access: {telegram_user.id}")
                if isinstance(event, Message):
                    await event.answer("⛔ Ваш аккаунт заблокирован.")
                elif isinstance(event, CallbackQuery):
                    await event.answer("⛔ Ваш аккаунт заблокирован.", show_alert=True)
                return

            # Обновляем информацию о пользователе
            user.username = telegram_user.username or ''
            user.first_name = telegram_user.first_name or ''
            user.last_name = telegram_user.last_name or ''
            user.is_active = True
            await user.asave()

            # Добавляем пользователя в data для использования в хендлерах
            data['db_user'] = user

        except TelegramUser.DoesNotExist:
            # Пользователь не найден - пропускаем, /start создаст его
            pass

        return await handler(event, data)
