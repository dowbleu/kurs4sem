"""Базовые фикстуры для тестов салона."""

from __future__ import annotations

from django.contrib.auth.models import User as DjangoUser
from django.utils import timezone
from datetime import timedelta

from salon.models import Booking, Master, MasterService, Service, User


class SalonTestDataMixin:
    """Общие тестовые данные: услуга, мастер, клиент."""

    @classmethod
    def create_base_data(cls) -> None:
        """
        Создаёт минимальный набор сущностей для тестов.
        """
        cls.service = Service.objects.create(
            title='Тестовая стрижка',
            description='Описание',
            price='1500.00',
            category='haircut',
        )
        cls.master = Master.objects.create(
            full_name='Тест Мастер',
            specialization='Стрижки',
            experience_years=5,
        )
        MasterService.objects.create(master=cls.master, service=cls.service)
        cls.salon_user = User.objects.create(
            name='Тест Клиент',
            email='client@test.com',
            role='client',
        )
        cls.django_user = DjangoUser.objects.create_user(
            username='client',
            email='client@test.com',
            password='TestPass123!',
            first_name='Тест',
        )
        cls.future_dt = timezone.now() + timedelta(days=3)
