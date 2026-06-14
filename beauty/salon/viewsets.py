"""DRF ViewSet-классы API салона LUMÉ."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from django.db.models import Avg, Count, Q, QuerySet
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.request import Request
from rest_framework.response import Response

from salon.filters import BookingFilter, MasterFilter, ReviewFilter, ServiceFilter
from salon.models import Booking, Master, Review, Service
from salon.serializers import (
    BookingSerializer,
    MasterSerializer,
    ReviewSerializer,
    ServiceSerializer,
)
from salon.validators import get_salon_user_for_django_user


class BookingViewSet(viewsets.ModelViewSet):
    """ViewSet для модели Booking с Q-запросами, фильтрацией и пагинацией."""

    serializer_class = BookingSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_class = BookingFilter
    search_fields = ['user__name', 'user__email', 'master__full_name', 'service__title']
    ordering_fields = ['appointment_datetime', 'created_at', 'status']
    ordering = ['-appointment_datetime']

    def get_queryset(self) -> QuerySet[Booking]:
        """
        Возвращает queryset записей с select_related и Q-фильтрами.

        Returns:
            QuerySet записей с оптимизированными JOIN.
        """
        queryset = Booking.objects.select_related('user', 'master', 'service').all()

        if self.request.user.is_authenticated:
            user_filter = self.request.query_params.get('my_bookings', None)
            if user_filter == 'true':
                salon_user = get_salon_user_for_django_user(self.request.user)
                if salon_user:
                    queryset = queryset.filter(Q(user=salon_user))
                else:
                    queryset = queryset.none()

        status_filter = self.request.query_params.get('status', None)
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        date_from = self.request.query_params.get('date_from', None)
        date_to = self.request.query_params.get('date_to', None)

        if date_from or date_to:
            q_objects = Q()
            if date_from:
                q_objects &= Q(appointment_datetime__gte=date_from)
            if date_to:
                q_objects &= Q(appointment_datetime__lte=date_to)
            queryset = queryset.filter(q_objects)

        priority = self.request.query_params.get('priority', None)
        if priority == 'high':
            future_date = timezone.now() + timedelta(days=7)
            queryset = queryset.filter(
                Q(status='confirmed') &
                Q(appointment_datetime__gte=timezone.now()) &
                Q(appointment_datetime__lte=future_date)
            )

        active_only = self.request.query_params.get('active_only', None)
        if active_only == 'true':
            queryset = queryset.filter(
                ~Q(status='cancelled') &
                (Q(status='confirmed') | Q(status='pending'))
            )

        upcoming_active = self.request.query_params.get('upcoming_active', None)
        if upcoming_active == 'true':
            queryset = queryset.filter(
                Q(appointment_datetime__gte=timezone.now()) &
                ~Q(status='completed') &
                ~Q(status='cancelled')
            )

        master_id = self.request.query_params.get('master_id', None)
        if master_id and status_filter:
            queryset = queryset.filter(
                Q(master_id=master_id) & Q(status=status_filter)
            )

        return queryset

    @action(detail=False, methods=['get'])
    def statistics(self, request: Request) -> Response:
        """
        Статистика по записям с использованием аннотаций.

        Args:
            request: HTTP-запрос.

        Returns:
            JSON со счётчиками по статусам.
        """
        status_stats = (
            Booking.objects.values('status')
            .annotate(count=Count('status'))
            .order_by('status')
        )
        stats_by_status = {item['status']: item['count'] for item in status_stats}

        future_date = timezone.now() + timedelta(days=30)
        upcoming = Booking.objects.filter(
            Q(appointment_datetime__gte=timezone.now()) &
            Q(appointment_datetime__lte=future_date) &
            Q(status__in=['pending', 'confirmed'])
        ).count()

        return Response({
            'total_bookings': Booking.objects.count(),
            'pending': stats_by_status.get('pending', 0),
            'confirmed': stats_by_status.get('confirmed', 0),
            'completed': stats_by_status.get('completed', 0),
            'cancelled': stats_by_status.get('cancelled', 0),
            'upcoming_30_days': upcoming,
            'by_status': stats_by_status,
        })


class MasterViewSet(viewsets.ModelViewSet):
    """ViewSet для модели Master с аннотациями и фильтрацией."""

    serializer_class = MasterSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_class = MasterFilter
    search_fields = ['full_name', 'specialization']
    ordering_fields = ['full_name', 'experience_years', 'created_at', 'avg_rating', 'bookings_count']
    ordering = ['full_name']

    def get_queryset(self) -> QuerySet[Master]:
        """
        Возвращает queryset мастеров с аннотациями avg_rating и bookings_count.

        Returns:
            QuerySet мастеров с prefetch и annotate.
        """
        queryset = (
            Master.objects.select_related('image')
            .prefetch_related('services')
            .annotate(
                bookings_count=Count('bookings', distinct=True),
                avg_rating=Avg('reviews__rating'),
                services_count=Count('services', distinct=True),
            )
        )

        min_experience = self.request.query_params.get('min_experience', None)
        max_experience = self.request.query_params.get('max_experience', None)

        if min_experience or max_experience:
            q_objects = Q()
            if min_experience:
                q_objects &= Q(experience_years__gte=min_experience)
            if max_experience:
                q_objects &= Q(experience_years__lte=max_experience)
            queryset = queryset.filter(q_objects)

        specialization = self.request.query_params.get('specialization', None)
        if specialization:
            queryset = queryset.filter(Q(specialization__icontains=specialization))

        experienced = self.request.query_params.get('experienced', None)
        if experienced == 'true':
            queryset = queryset.filter(
                Q(experience_years__gte=5) | Q(specialization__icontains='стрижк')
            )

        senior_not_junior = self.request.query_params.get('senior_not_junior', None)
        if senior_not_junior == 'true':
            queryset = queryset.filter(
                (Q(experience_years__gte=5) | Q(specialization__icontains='стрижк') | Q(specialization__icontains='окрашивание')) &
                ~Q(experience_years__lt=1)
            )

        return queryset

    @action(detail=True, methods=['post'])
    def add_service(self, request: Request, pk: int | None = None) -> Response:
        """
        Добавляет услугу мастеру.

        Args:
            request: HTTP-запрос с service_id в body.
            pk: ID мастера.

        Returns:
            Сообщение об успехе или ошибка 400/404.
        """
        master = self.get_object()
        service_id = request.data.get('service_id')

        if not service_id:
            return Response(
                {'error': 'service_id is required'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            service = Service.objects.get(pk=service_id)
        except Service.DoesNotExist:
            return Response(
                {'error': 'Service not found'},
                status=status.HTTP_404_NOT_FOUND,
            )

        master.services.add(service)
        return Response({
            'message': f'Услуга "{service.title}" добавлена мастеру "{master.full_name}"',
        }, status=status.HTTP_200_OK)


class ServiceViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet для модели Service с аннотациями и фильтрацией Django Filter."""

    serializer_class = ServiceSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_class = ServiceFilter
    search_fields = ['title', 'description']
    ordering_fields = ['title', 'price', 'created_at', 'booking_count']
    ordering = ['title']

    def get_serializer_context(self) -> dict[str, Any]:
        """
        Передаёт флаг include_popularity в сериализатор через контекст.

        Returns:
            Контекст сериализатора с дополнительными ключами.
        """
        context = super().get_serializer_context()
        context['include_popularity'] = (
            self.request.query_params.get('include_popularity') == 'true'
        )
        return context

    def get_queryset(self) -> QuerySet[Service]:
        """
        Возвращает queryset услуг с аннотациями booking_count и masters_count.

        Returns:
            QuerySet услуг.
        """
        queryset = Service.objects.annotate(
            booking_count=Count('bookings', distinct=True),
            masters_count=Count('masters', distinct=True),
        )

        min_price = self.request.query_params.get('min_price', None)
        max_price = self.request.query_params.get('max_price', None)

        if min_price or max_price:
            q_objects = Q()
            if min_price:
                q_objects &= Q(price__gte=min_price)
            if max_price:
                q_objects &= Q(price__lte=max_price)
            queryset = queryset.filter(q_objects)

        search_term = self.request.query_params.get('search', None)
        if search_term:
            queryset = queryset.filter(
                Q(title__icontains=search_term) | Q(description__icontains=search_term)
            )

        return queryset.distinct()


class ReviewViewSet(viewsets.ModelViewSet):
    """ViewSet для отзывов с валидацией БЛ."""

    serializer_class = ReviewSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_class = ReviewFilter
    search_fields = ['comment', 'user__name', 'master__full_name']
    ordering_fields = ['created_at', 'rating']
    ordering = ['-created_at']

    def get_queryset(self) -> QuerySet[Review]:
        """
        Возвращает queryset отзывов с select_related.

        Returns:
            QuerySet отзывов.
        """
        queryset = Review.objects.select_related('user', 'master').all()

        if self.request.user.is_authenticated:
            my_reviews = self.request.query_params.get('my_reviews', None)
            if my_reviews == 'true':
                salon_user = get_salon_user_for_django_user(self.request.user)
                if salon_user:
                    queryset = queryset.filter(user=salon_user)
                else:
                    queryset = queryset.none()

        return queryset

    def perform_create(self, serializer: Any) -> None:
        """
        Сохраняет отзыв от имени текущего клиента или указанного admin-ом user.

        Args:
            serializer: Валидированный сериализатор отзыва.
        """
        if not self.request.user.is_authenticated:
            serializer.save()
            return

        if self.request.user.is_staff and serializer.validated_data.get('user'):
            serializer.save()
            return

        salon_user = get_salon_user_for_django_user(
            self.request.user,
            create_if_missing=True,
        )
        if salon_user is None:
            raise ValidationError({
                'user': (
                    'Не найден профиль клиента салона для этого аккаунта. '
                    'Укажите email в Django Admin или зарегистрируйтесь через сайт.'
                ),
            })
        serializer.save(user=salon_user)
