"""Django-filter FilterSet-классы для API."""

from __future__ import annotations

import django_filters

from salon.models import Booking, Master, Review, Service


class BookingFilter(django_filters.FilterSet):
    """Фильтр для модели Booking по статусу, дате, клиенту, мастеру и услуге."""

    status = django_filters.ChoiceFilter(choices=Booking.STATUS_CHOICES)
    date_from = django_filters.DateTimeFilter(field_name='appointment_datetime', lookup_expr='gte')
    date_to = django_filters.DateTimeFilter(field_name='appointment_datetime', lookup_expr='lte')
    user = django_filters.NumberFilter(field_name='user__user_id')
    master = django_filters.NumberFilter(field_name='master__master_id')
    service = django_filters.NumberFilter(field_name='service__service_id')

    class Meta:
        model = Booking
        fields = ['status', 'user', 'master', 'service']


class MasterFilter(django_filters.FilterSet):
    """Фильтр для модели Master по опыту и специализации."""

    min_experience = django_filters.NumberFilter(field_name='experience_years', lookup_expr='gte')
    max_experience = django_filters.NumberFilter(field_name='experience_years', lookup_expr='lte')
    specialization = django_filters.CharFilter(field_name='specialization', lookup_expr='icontains')

    class Meta:
        model = Master
        fields = ['specialization', 'experience_years']


class ServiceFilter(django_filters.FilterSet):
    """Фильтр услуг по цене, категории и мастеру."""

    min_price = django_filters.NumberFilter(field_name='price', lookup_expr='gte')
    max_price = django_filters.NumberFilter(field_name='price', lookup_expr='lte')
    category = django_filters.ChoiceFilter(choices=Service.CATEGORY_CHOICES)
    master = django_filters.NumberFilter(field_name='masters__master_id')
    title = django_filters.CharFilter(field_name='title', lookup_expr='icontains')

    class Meta:
        model = Service
        fields = ['title', 'price', 'category', 'master']


class ReviewFilter(django_filters.FilterSet):
    """Фильтр для модели Review по рейтингу и мастеру."""

    min_rating = django_filters.NumberFilter(field_name='rating', lookup_expr='gte')
    max_rating = django_filters.NumberFilter(field_name='rating', lookup_expr='lte')
    master = django_filters.NumberFilter(field_name='master__master_id')

    class Meta:
        model = Review
        fields = ['rating', 'master']
