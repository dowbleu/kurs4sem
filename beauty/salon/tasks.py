"""Периодические и фоновые задачи Celery для салона LUMÉ."""

from __future__ import annotations

import logging
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.db.models import Count
from django.utils import timezone

from salon.models import Booking

logger = logging.getLogger(__name__)


@shared_task(name='salon.tasks.send_booking_reminders')
def send_booking_reminders() -> int:
    """
    Отправляет email-напоминания клиентам за 24 часа до записи.

    Returns:
        Количество отправленных писем.
    """
    now = timezone.now()
    window_start = now + timedelta(hours=23)
    window_end = now + timedelta(hours=25)

    bookings = Booking.objects.select_related('user', 'master', 'service').filter(
        status='confirmed',
        appointment_datetime__gte=window_start,
        appointment_datetime__lte=window_end,
    )

    sent_count = 0
    for booking in bookings:
        if not booking.user.email:
            continue
        subject = f'Напоминание: запись в LUMÉ — {booking.appointment_datetime:%d.%m.%Y %H:%M}'
        message = (
            f'Здравствуйте, {booking.user.name}!\n\n'
            f'Напоминаем о записи:\n'
            f'Мастер: {booking.master.full_name}\n'
            f'Услуга: {booking.service.title}\n'
            f'Дата и время: {booking.appointment_datetime:%d.%m.%Y %H:%M}\n\n'
            f'Салон красоты LUMÉ'
        )
        send_mail(
            subject,
            message,
            settings.DEFAULT_FROM_EMAIL,
            [booking.user.email],
            fail_silently=False,
        )
        sent_count += 1
        logger.info('Reminder sent for booking %s', booking.pk)

    return sent_count


@shared_task(name='salon.tasks.send_daily_statistics_email')
def send_daily_statistics_email() -> str:
    """
    Отправляет ежедневную статистику по записям на ADMIN_EMAIL.

    Returns:
        Текст отправленного сообщения.
    """
    stats = dict(
        Booking.objects.values('status')
        .annotate(count=Count('status'))
        .values_list('status', 'count')
    )
    total = Booking.objects.count()
    upcoming = Booking.objects.filter(
        appointment_datetime__gte=timezone.now(),
        status__in=['pending', 'confirmed'],
    ).count()

    body = (
        f'Ежедневная статистика LUMÉ ({timezone.now():%d.%m.%Y})\n\n'
        f'Всего записей: {total}\n'
        f'Ожидают подтверждения: {stats.get("pending", 0)}\n'
        f'Подтверждены: {stats.get("confirmed", 0)}\n'
        f'Завершены: {stats.get("completed", 0)}\n'
        f'Отменены: {stats.get("cancelled", 0)}\n'
        f'Предстоящие активные: {upcoming}\n'
    )

    recipient = getattr(settings, 'ADMIN_EMAIL', None) or settings.DEFAULT_FROM_EMAIL
    send_mail(
        'Статистика LUMÉ за день',
        body,
        settings.DEFAULT_FROM_EMAIL,
        [recipient],
        fail_silently=False,
    )
    return body


@shared_task(name='salon.tasks.cancel_expired_pending_bookings')
def cancel_expired_pending_bookings() -> int:
    """
    Отменяет pending-записи, дата которых уже прошла.

    Returns:
        Количество отменённых записей.
    """
    expired = Booking.objects.filter(
        status='pending',
        appointment_datetime__lt=timezone.now(),
    )
    count = expired.count()
    expired.update(status='cancelled')
    logger.info('Cancelled %s expired pending bookings', count)
    return count
