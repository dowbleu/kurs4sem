"""Тесты REST API."""

from __future__ import annotations

from django.contrib.auth.models import User as DjangoUser
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from salon.models import Booking
from salon.tests.base import SalonTestDataMixin


class ServiceAPITests(SalonTestDataMixin, APITestCase):
    """Тесты API услуг."""

    @classmethod
    def setUpTestData(cls) -> None:
        cls.create_base_data()

    def test_list_services_returns_200(self) -> None:
        """GET /api/services/ возвращает список услуг."""
        url = reverse('service-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(response.data['count'], 1)

    def test_filter_services_by_category(self) -> None:
        """Фильтр category=haircut возвращает только стрижки."""
        url = reverse('service-list')
        response = self.client.get(url, {'category': 'haircut'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for item in response.data['results']:
            self.assertEqual(item['category'], 'haircut')

    def test_services_include_annotations(self) -> None:
        """Ответ содержит аннотации booking_count и masters_count."""
        url = reverse('service-list')
        response = self.client.get(url)
        first = response.data['results'][0]
        self.assertIn('booking_count', first)
        self.assertIn('masters_count', first)


class BookingAPITests(SalonTestDataMixin, APITestCase):
    """Тесты API записей."""

    @classmethod
    def setUpTestData(cls) -> None:
        cls.create_base_data()
        cls.admin = DjangoUser.objects.create_user(
            username='admin', email='admin@test.com', password='Admin123!',
        )
        cls.admin.is_staff = True
        cls.admin.save()
        cls.token = Token.objects.create(user=cls.admin)

    def test_create_booking_requires_auth(self) -> None:
        """POST /api/bookings/ без токена возвращает 401."""
        url = reverse('booking-list')
        payload = {
            'user': self.salon_user.pk,
            'master': self.master.pk,
            'service': self.service.pk,
            'appointment_datetime': self.future_dt.isoformat(),
            'status': 'pending',
        }
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_create_booking_with_valid_data(self) -> None:
        """POST /api/bookings/ с токеном создаёт запись."""
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')
        url = reverse('booking-list')
        payload = {
            'user': self.salon_user.pk,
            'master': self.master.pk,
            'service': self.service.pk,
            'appointment_datetime': self.future_dt.isoformat(),
            'status': 'pending',
        }
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Booking.objects.filter(user=self.salon_user).exists())

    def test_booking_statistics_action(self) -> None:
        """GET /api/bookings/statistics/ возвращает статистику."""
        url = reverse('booking-statistics')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('by_status', response.data)


class AuthAPITests(APITestCase):
    """Тесты получения токена."""

    def test_obtain_token_success(self) -> None:
        """POST /api/auth/token/ возвращает токен."""
        DjangoUser.objects.create_user(
            username='apiuser', email='api@test.com', password='ApiPass123!',
        )
        url = reverse('api-token')
        response = self.client.post(
            url,
            {'username': 'apiuser', 'password': 'ApiPass123!'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('token', response.data)
