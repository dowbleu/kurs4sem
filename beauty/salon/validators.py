"""Общие правила бизнес-логики для форм и сериализаторов."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from django.core.exceptions import ValidationError
from django.utils import timezone

if TYPE_CHECKING:
    from django.contrib.auth.models import User as DjangoUser
    from salon.models import Master, Service, User

ACTIVE_BOOKING_STATUSES = ('pending', 'confirmed')


def validate_future_datetime(
    value: datetime | None,
    message: str | None = None,
) -> datetime | None:
    """
    BL-01: проверяет, что дата и время записи в будущем.

    Args:
        value: Дата и время записи.
        message: Пользовательское сообщение об ошибке.

    Returns:
        Проверенное значение datetime или None.

    Raises:
        ValidationError: Если дата не в будущем.
    """
    if value is None:
        return value

    if timezone.is_naive(value):
        value = timezone.make_aware(value)

    if value <= timezone.now():
        raise ValidationError(
            message or 'Дата и время записи должны быть в будущем. '
            'Выберите дату позже текущего момента.'
        )
    return value


def validate_master_provides_service(master: Master | None, service: Service | None) -> None:
    """
    BL-02: мастер должен оказывать выбранную услугу.

    Args:
        master: Объект мастера.
        service: Объект услуги.

    Raises:
        ValidationError: Если мастер не оказывает услугу.
    """
    if master and service and not master.services.filter(pk=service.pk).exists():
        raise ValidationError(
            f'Мастер «{master.full_name}» не оказывает услугу «{service.title}». '
            'Выберите другого мастера или другую услугу.'
        )


def validate_no_double_booking(
    master: Master | None,
    appointment_datetime: datetime | None,
    exclude_booking_id: int | None = None,
) -> None:
    """
    BL-03: у мастера не может быть двух активных записей на одно время.

    Args:
        master: Объект мастера.
        appointment_datetime: Дата и время записи.
        exclude_booking_id: ID записи, исключаемой из проверки (при редактировании).

    Raises:
        ValidationError: Если время уже занято.
    """
    if not master or not appointment_datetime:
        return

    from salon.models import Booking

    queryset = Booking.objects.filter(
        master=master,
        appointment_datetime=appointment_datetime,
        status__in=ACTIVE_BOOKING_STATUSES,
    )
    if exclude_booking_id:
        queryset = queryset.exclude(pk=exclude_booking_id)

    if queryset.exists():
        raise ValidationError(
            f'На {appointment_datetime.strftime("%d.%m.%Y %H:%M")} '
            f'у мастера «{master.full_name}» уже есть активная запись.'
        )


def validate_completed_booking_for_review(user: User, master: Master) -> None:
    """
    BL-11: отзыв возможен только после завершённой записи.

    Args:
        user: Клиент салона.
        master: Мастер.

    Raises:
        ValidationError: Если нет завершённой записи.
    """
    from salon.models import Booking

    if not Booking.objects.filter(
        user=user,
        master=master,
        status='completed',
    ).exists():
        raise ValidationError(
            'Отзыв можно оставить только после завершённой записи к этому мастеру.'
        )


def validate_unique_review(
    user: User,
    master: Master,
    exclude_review_id: int | None = None,
) -> None:
    """
    BL-12: один отзыв на пару клиент + мастер.

    Args:
        user: Клиент салона.
        master: Мастер.
        exclude_review_id: ID отзыва, исключаемого из проверки.

    Raises:
        ValidationError: Если отзыв уже существует.
    """
    from salon.models import Review

    queryset = Review.objects.filter(user=user, master=master)
    if exclude_review_id:
        queryset = queryset.exclude(pk=exclude_review_id)

    if queryset.exists():
        raise ValidationError('Вы уже оставляли отзыв об этом мастере.')


def get_salon_user_for_django_user(
    django_user: DjangoUser,
    create_if_missing: bool = False,
) -> User | None:
    """
    Находит salon.User по email Django-пользователя.

    Args:
        django_user: Объект auth.User.
        create_if_missing: Создать профиль салона, если не найден.

    Returns:
        Объект salon.User или None.
    """
    from salon.models import User as SalonUser

    email = (django_user.email or '').strip()
    if not email:
        return None

    try:
        return SalonUser.objects.get(email=email)
    except SalonUser.DoesNotExist:
        if not create_if_missing:
            return None
        return SalonUser.objects.create(
            name=django_user.first_name or django_user.username,
            email=email,
            role='admin' if django_user.is_staff else 'client',
        )
