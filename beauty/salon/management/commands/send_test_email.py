"""Отправка тестового письма."""

from __future__ import annotations

from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    """Отправляет тестовое письмо через настроенный SMTP."""

    help = 'Отправляет тестовое письмо на указанный адрес'

    def add_arguments(self, parser) -> None:
        """
        Добавляет аргумент email получателя.

        Args:
            parser: Парсер аргументов Django.
        """
        parser.add_argument(
            '--to',
            default=settings.DEFAULT_FROM_EMAIL,
            help='Email получателя',
        )

    def handle(self, *args, **options) -> None:
        """
        Отправляет тестовое письмо.

        Args:
            *args: Позиционные аргументы.
            **options: Опции команды, включая to.
        """
        recipient = options['to']
        send_mail(
            subject='Тест LUMÉ',
            message='Тестовое письмо от системы LUMÉ.',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient],
            fail_silently=False,
        )
        self.stdout.write(self.style.SUCCESS(f'Письмо отправлено на {recipient}'))
