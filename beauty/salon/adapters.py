"""Адаптеры django-allauth для интеграции с salon.User."""

from __future__ import annotations

from allauth.account.adapter import DefaultAccountAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter

from salon.validators import get_salon_user_for_django_user


class SalonAccountAdapter(DefaultAccountAdapter):
    """Перенаправление после входа и регистрации."""

    def get_login_redirect_url(self, request) -> str:
        """
        URL после успешного входа.

        Args:
            request: HTTP-запрос.

        Returns:
            Путь к списку записей.
        """
        return '/bookings/'


class SalonSocialAccountAdapter(DefaultSocialAccountAdapter):
    """Создание профиля salon.User при OAuth-входе."""

    def save_user(self, request, sociallogin, form=None):
        """
        Сохраняет Django-пользователя и создаёт salon.User.

        Args:
            request: HTTP-запрос.
            sociallogin: Объект социального входа allauth.
            form: Опциональная форма регистрации.

        Returns:
            Созданный или обновлённый Django-пользователь.
        """
        user = super().save_user(request, sociallogin, form)
        get_salon_user_for_django_user(user, create_if_missing=True)
        return user
