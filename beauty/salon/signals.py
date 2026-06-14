"""Сигналы для записи истории изменений Booking и Master."""

from __future__ import annotations

from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.db.models import Model
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from salon.models import Booking, ChangeHistory, Master


def save_change_history(
    instance: Model,
    action: str,
    changed_by: str = '',
    old_values: dict[str, Any] | None = None,
) -> None:
    """
    Сохраняет запись в ChangeHistory.

    Args:
        instance: Изменённый объект.
        action: Тип действия (created, updated, deleted).
        changed_by: Имя пользователя, внёсшего изменение.
        old_values: Словарь старых значений полей.
    """
    content_type = ContentType.objects.get_for_model(instance)
    changes: dict[str, dict[str, str]] = {}

    if old_values:
        for field, old_value in old_values.items():
            new_value = getattr(instance, field, None)
            if old_value != new_value:
                changes[field] = {
                    'old': str(old_value),
                    'new': str(new_value),
                }

    ChangeHistory.objects.create(
        content_type=content_type,
        object_id=instance.pk,
        action=action,
        changed_by=changed_by,
        changes=changes,
    )


@receiver(pre_save, sender=Booking)
def booking_pre_save(sender: type[Booking], instance: Booking, **kwargs: Any) -> None:
    """
    Сохраняет старые значения Booking перед обновлением.

    Args:
        sender: Класс модели Booking.
        instance: Объект записи.
    """
    if instance.pk:
        try:
            old_instance = Booking.objects.get(pk=instance.pk)
            instance._old_values = {
                'status': old_instance.status,
                'appointment_datetime': old_instance.appointment_datetime,
                'master_id': old_instance.master_id,
                'service_id': old_instance.service_id,
            }
        except Booking.DoesNotExist:
            instance._old_values = {}


@receiver(post_save, sender=Booking)
def booking_post_save(
    sender: type[Booking],
    instance: Booking,
    created: bool,
    **kwargs: Any,
) -> None:
    """
    Записывает историю изменений после сохранения Booking.

    Args:
        sender: Класс модели Booking.
        instance: Объект записи.
        created: True, если объект создан.
    """
    action = 'created' if created else 'updated'
    old_values = getattr(instance, '_old_values', None)
    save_change_history(instance, action, old_values=old_values)


@receiver(post_delete, sender=Booking)
def booking_post_delete(sender: type[Booking], instance: Booking, **kwargs: Any) -> None:
    """
    Записывает историю после удаления Booking.

    Args:
        sender: Класс модели Booking.
        instance: Удалённый объект записи.
    """
    save_change_history(instance, 'deleted')


@receiver(pre_save, sender=Master)
def master_pre_save(sender: type[Master], instance: Master, **kwargs: Any) -> None:
    """
    Сохраняет старые значения Master перед обновлением.

    Args:
        sender: Класс модели Master.
        instance: Объект мастера.
    """
    if instance.pk:
        try:
            old_instance = Master.objects.get(pk=instance.pk)
            instance._old_values = {
                'full_name': old_instance.full_name,
                'specialization': old_instance.specialization,
                'experience_years': old_instance.experience_years,
            }
        except Master.DoesNotExist:
            instance._old_values = {}


@receiver(post_save, sender=Master)
def master_post_save(
    sender: type[Master],
    instance: Master,
    created: bool,
    **kwargs: Any,
) -> None:
    """
    Записывает историю изменений после сохранения Master.

    Args:
        sender: Класс модели Master.
        instance: Объект мастера.
        created: True, если объект создан.
    """
    action = 'created' if created else 'updated'
    old_values = getattr(instance, '_old_values', None)
    save_change_history(instance, action, old_values=old_values)
