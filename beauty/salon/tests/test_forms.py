"""Тесты форм и сериализаторов."""

from __future__ import annotations

from django.test import TestCase
from django.utils import timezone
from datetime import timedelta

from salon.forms import BookingForm, CustomUserCreationForm
from salon.serializers import BookingSerializer, ReviewSerializer
from salon.models import Booking, Review
from salon.tests.base import SalonTestDataMixin


class BookingFormTests(SalonTestDataMixin, TestCase):
    """Тесты формы записи."""

    @classmethod
    def setUpTestData(cls) -> None:
        cls.create_base_data()

    def test_booking_form_valid_future_date(self) -> None:
        """Форма принимает корректные данные."""
        form = BookingForm(data={
            'user': self.salon_user.pk,
            'master': self.master.pk,
            'service': self.service.pk,
            'appointment_datetime': self.future_dt.strftime('%Y-%m-%dT%H:%M'),
            'status': 'pending',
        })
        self.assertTrue(form.is_valid(), form.errors)

    def test_booking_form_rejects_past_date(self) -> None:
        """Форма отклоняет дату в прошлом."""
        past = timezone.now() - timedelta(days=1)
        form = BookingForm(data={
            'user': self.salon_user.pk,
            'master': self.master.pk,
            'service': self.service.pk,
            'appointment_datetime': past.strftime('%Y-%m-%dT%H:%M'),
        })
        self.assertFalse(form.is_valid())


class ReviewSerializerTests(SalonTestDataMixin, TestCase):
    """Тесты сериализатора отзывов."""

    @classmethod
    def setUpTestData(cls) -> None:
        cls.create_base_data()
        Booking.objects.create(
            user=cls.salon_user,
            master=cls.master,
            service=cls.service,
            appointment_datetime=cls.future_dt,
            status='completed',
        )

    def test_review_serializer_valid_rating(self) -> None:
        """Сериализатор принимает рейтинг 1–5."""
        serializer = ReviewSerializer(data={
            'user': self.salon_user.pk,
            'master': self.master.pk,
            'rating': 5,
            'comment': 'Отлично',
        })
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_review_serializer_invalid_rating(self) -> None:
        """Сериализатор отклоняет рейтинг 0."""
        serializer = ReviewSerializer(data={
            'user': self.salon_user.pk,
            'master': self.master.pk,
            'rating': 0,
        })
        self.assertFalse(serializer.is_valid())


class RegistrationFormTests(TestCase):
    """Тесты формы регистрации."""

    def test_registration_form_duplicate_email(self) -> None:
        """Форма отклоняет уже занятый email."""
        from salon.models import User
        User.objects.create(name='Existing', email='dup@test.com', role='client')
        form = CustomUserCreationForm(data={
            'username': 'newname',
            'first_name': 'Иван',
            'email': 'dup@test.com',
            'password1': 'ComplexPass123!',
            'password2': 'ComplexPass123!',
        })
        self.assertFalse(form.is_valid())
        self.assertIn('email', form.errors)
