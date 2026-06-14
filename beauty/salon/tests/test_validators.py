"""Тесты валидаторов бизнес-логики."""

from __future__ import annotations

from django.contrib.auth.models import User as DjangoUser
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone
from datetime import timedelta

from salon.models import Booking, Master, MasterService, Review, Service, User
from salon.validators import (
    get_salon_user_for_django_user,
    validate_completed_booking_for_review,
    validate_future_datetime,
    validate_master_provides_service,
    validate_no_double_booking,
    validate_unique_review,
)
from salon.tests.base import SalonTestDataMixin


class ValidateFutureDatetimeTests(SalonTestDataMixin, TestCase):
    """Тесты BL-01: дата записи в будущем."""

    @classmethod
    def setUpTestData(cls) -> None:
        cls.create_base_data()

    def test_future_datetime_is_valid(self) -> None:
        """Дата в будущем проходит валидацию."""
        future = timezone.now() + timedelta(days=1)
        result = validate_future_datetime(future)
        self.assertEqual(result, future)

    def test_past_datetime_raises_error(self) -> None:
        """Дата в прошлом вызывает ValidationError."""
        past = timezone.now() - timedelta(hours=1)
        with self.assertRaises(ValidationError):
            validate_future_datetime(past)


class ValidateMasterServiceTests(SalonTestDataMixin, TestCase):
    """Тесты BL-02: мастер оказывает услугу."""

    @classmethod
    def setUpTestData(cls) -> None:
        cls.create_base_data()

    def test_master_with_service_is_valid(self) -> None:
        """Мастер, оказывающий услугу, проходит проверку."""
        try:
            validate_master_provides_service(self.master, self.service)
        except ValidationError:
            self.fail('Не должно быть ValidationError')

    def test_master_without_service_raises_error(self) -> None:
        """Мастер без услуги вызывает ValidationError."""
        other_service = Service.objects.create(
            title='Маникюр',
            description='',
            price='800.00',
            category='manicure',
        )
        with self.assertRaises(ValidationError):
            validate_master_provides_service(self.master, other_service)


class ValidateDoubleBookingTests(SalonTestDataMixin, TestCase):
    """Тесты BL-03: нет двойной записи."""

    @classmethod
    def setUpTestData(cls) -> None:
        cls.create_base_data()

    def test_double_booking_raises_error(self) -> None:
        """Вторая запись на то же время вызывает ValidationError."""
        Booking.objects.create(
            user=self.salon_user,
            master=self.master,
            service=self.service,
            appointment_datetime=self.future_dt,
            status='confirmed',
        )
        with self.assertRaises(ValidationError):
            validate_no_double_booking(self.master, self.future_dt)


class ReviewValidatorTests(SalonTestDataMixin, TestCase):
    """Тесты BL-11 и BL-12 для отзывов."""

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

    def test_review_requires_completed_booking(self) -> None:
        """Без завершённой записи отзыв запрещён."""
        other_master = Master.objects.create(
            full_name='Другой',
            specialization='X',
            experience_years=1,
        )
        with self.assertRaises(ValidationError):
            validate_completed_booking_for_review(self.salon_user, other_master)

    def test_unique_review_per_master(self) -> None:
        """Повторный отзыв на того же мастера запрещён."""
        Review.objects.create(
            user=self.salon_user,
            master=self.master,
            rating=5,
            comment='Первый',
        )
        with self.assertRaises(ValidationError):
            validate_unique_review(self.salon_user, self.master)


class GetSalonUserTests(TestCase):
    """Тесты поиска salon.User по Django-пользователю."""

    def test_get_existing_salon_user(self) -> None:
        """Возвращает существующий профиль салона."""
        User.objects.create(name='A', email='a@b.com', role='client')
        django_user = DjangoUser.objects.create_user(
            username='ab', email='a@b.com', password='pass',
        )
        salon_user = get_salon_user_for_django_user(django_user)
        self.assertIsNotNone(salon_user)
        self.assertEqual(salon_user.email, 'a@b.com')

    def test_create_salon_user_if_missing(self) -> None:
        """Создаёт профиль при create_if_missing=True."""
        django_user = DjangoUser.objects.create_user(
            username='newuser',
            email='new@test.com',
            password='pass',
        )
        salon_user = get_salon_user_for_django_user(django_user, create_if_missing=True)
        self.assertIsNotNone(salon_user)
        self.assertTrue(User.objects.filter(email='new@test.com').exists())
