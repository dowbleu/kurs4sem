"""Тесты Celery-задач."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone

from salon.models import Booking
from salon.tasks import (
    cancel_expired_pending_bookings,
    send_booking_reminders,
    send_daily_statistics_email,
)
from salon.tests.base import SalonTestDataMixin


@override_settings(
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    DEFAULT_FROM_EMAIL='test@salon.local',
    ADMIN_EMAIL='admin@salon.local',
)
class CeleryTasksTests(SalonTestDataMixin, TestCase):
    """Тесты периодических задач."""

    @classmethod
    def setUpTestData(cls) -> None:
        cls.create_base_data()

    @patch('salon.tasks.send_mail')
    def test_send_booking_reminders_sends_email(self, mock_send_mail) -> None:
        """Напоминание отправляется для подтверждённой записи через 24 часа."""
        appointment = timezone.now() + timedelta(hours=24)
        Booking.objects.create(
            user=self.salon_user,
            master=self.master,
            service=self.service,
            appointment_datetime=appointment,
            status='confirmed',
        )
        sent = send_booking_reminders()
        self.assertEqual(sent, 1)
        mock_send_mail.assert_called_once()

    @patch('salon.tasks.send_mail')
    def test_send_daily_statistics_email(self, mock_send_mail) -> None:
        """Ежедневная статистика отправляется на ADMIN_EMAIL."""
        result = send_daily_statistics_email()
        self.assertIn('Ежедневная статистика', result)
        mock_send_mail.assert_called_once()

    def test_cancel_expired_pending_bookings(self) -> None:
        """Просроченные pending-записи отменяются."""
        Booking.objects.create(
            user=self.salon_user,
            master=self.master,
            service=self.service,
            appointment_datetime=timezone.now() - timedelta(days=1),
            status='pending',
        )
        count = cancel_expired_pending_bookings()
        self.assertEqual(count, 1)
        booking = Booking.objects.get(user=self.salon_user)
        self.assertEqual(booking.status, 'cancelled')
