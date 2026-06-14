"""DRF-сериализаторы моделей салона с валидацией бизнес-логики."""

from __future__ import annotations

from rest_framework import serializers
from django.utils import timezone
from .models import Booking, Master, Service, User, Review
from .validators import (
    validate_future_datetime,
    validate_master_provides_service,
    validate_no_double_booking,
    validate_completed_booking_for_review,
    validate_unique_review,
)


class UserSerializer(serializers.ModelSerializer):
    """Сериализатор для модели User"""

    role_display = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['user_id', 'name', 'email', 'role', 'role_display', 'created_at']
        read_only_fields = ['user_id', 'created_at']

    def get_role_display(self, obj):
        return obj.get_role_display()


class ServiceSerializer(serializers.ModelSerializer):
    """Сериализатор для модели Service с аннотациями и контекстом."""

    category_display = serializers.SerializerMethodField()
    booking_count = serializers.IntegerField(read_only=True, required=False)
    masters_count = serializers.IntegerField(read_only=True, required=False)
    popularity_label = serializers.SerializerMethodField()

    class Meta:
        model = Service
        fields = [
            'service_id', 'title', 'description', 'price', 'category',
            'category_display', 'booking_count', 'masters_count',
            'popularity_label', 'created_at', 'updated_at',
        ]
        read_only_fields = ['service_id', 'created_at', 'updated_at']

    def get_category_display(self, obj):
        return obj.get_category_display()

    def get_popularity_label(self, obj):
        """Метка популярности услуги по числу записей."""
        if not self.context.get('include_popularity'):
            return None

        count = getattr(obj, 'booking_count', None)
        if count is None:
            count = obj.bookings.count()

        if count >= 10:
            return 'popular'
        if count >= 3:
            return 'moderate'
        return 'new'

    def validate_price(self, value):
        """BL-08: цена услуги должна быть больше 0."""
        if value <= 0:
            raise serializers.ValidationError('Цена услуги должна быть больше 0.')
        return value


class MasterSerializer(serializers.ModelSerializer):
    """Сериализатор для модели Master с SerializerMethodField и аннотациями."""

    experience_level = serializers.SerializerMethodField()
    avg_rating = serializers.FloatField(read_only=True, required=False)
    bookings_count = serializers.IntegerField(read_only=True, required=False)
    services_count = serializers.SerializerMethodField()

    class Meta:
        model = Master
        fields = [
            'master_id', 'full_name', 'specialization', 'experience_years',
            'experience_level', 'avg_rating', 'bookings_count', 'services_count',
            'image', 'created_at', 'updated_at',
        ]
        read_only_fields = ['master_id', 'created_at', 'updated_at']

    def get_experience_level(self, obj):
        years = obj.experience_years
        if years >= 5:
            return 'senior'
        if years >= 3:
            return 'middle'
        return 'junior'

    def get_services_count(self, obj):
        if hasattr(obj, 'services_count'):
            return obj.services_count
        return obj.services.count()


class BookingSerializer(serializers.ModelSerializer):
    """Сериализатор для модели Booking с валидацией БЛ."""

    user_detail = UserSerializer(source='user', read_only=True)
    master_detail = MasterSerializer(source='master', read_only=True)
    service_detail = ServiceSerializer(source='service', read_only=True)
    status_display = serializers.SerializerMethodField()
    is_upcoming = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = [
            'booking_id', 'user', 'user_detail', 'master', 'master_detail',
            'service', 'service_detail', 'appointment_datetime', 'status',
            'status_display', 'is_upcoming', 'created_at',
        ]
        read_only_fields = ['booking_id', 'created_at']

    def get_status_display(self, obj):
        return obj.get_status_display()

    def get_is_upcoming(self, obj):
        return (
            obj.appointment_datetime > timezone.now()
            and obj.status in ('pending', 'confirmed')
        )

    def validate_appointment_datetime(self, value):
        try:
            return validate_future_datetime(value)
        except Exception as exc:
            message = exc.messages[0] if hasattr(exc, 'messages') else str(exc)
            raise serializers.ValidationError(message)

    def validate(self, attrs):
        master = attrs.get('master', getattr(self.instance, 'master', None))
        service = attrs.get('service', getattr(self.instance, 'service', None))
        appointment_datetime = attrs.get(
            'appointment_datetime',
            getattr(self.instance, 'appointment_datetime', None),
        )

        errors = {}
        try:
            validate_master_provides_service(master, service)
        except Exception as exc:
            message = exc.messages[0] if hasattr(exc, 'messages') else str(exc)
            errors['service'] = message

        try:
            exclude_id = self.instance.pk if self.instance else None
            validate_no_double_booking(master, appointment_datetime, exclude_id)
        except Exception as exc:
            message = exc.messages[0] if hasattr(exc, 'messages') else str(exc)
            errors['appointment_datetime'] = message

        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class ReviewSerializer(serializers.ModelSerializer):
    """Сериализатор для модели Review с валидацией БЛ."""

    user_detail = UserSerializer(source='user', read_only=True)
    master_detail = MasterSerializer(source='master', read_only=True)
    rating_stars = serializers.SerializerMethodField()
    can_edit = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = [
            'review_id', 'user', 'user_detail', 'master', 'master_detail',
            'rating', 'rating_stars', 'comment', 'can_edit', 'created_at',
        ]
        read_only_fields = ['review_id', 'created_at']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get('request')
        if request and request.user.is_authenticated and not request.user.is_staff:
            self.fields['user'].read_only = True

    def get_rating_stars(self, obj):
        return '★' * obj.rating + '☆' * (5 - obj.rating)

    def get_can_edit(self, obj):
        """Поле зависит от контекста: текущий пользователь — автор отзыва."""
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            return False
        return obj.user.email == request.user.email

    def validate_rating(self, value):
        """BL-10: рейтинг от 1 до 5."""
        if value < 1 or value > 5:
            raise serializers.ValidationError('Рейтинг должен быть от 1 до 5.')
        return value

    def validate(self, attrs):
        user = attrs.get('user', getattr(self.instance, 'user', None))
        master = attrs.get('master', getattr(self.instance, 'master', None))

        errors = {}
        try:
            validate_completed_booking_for_review(user, master)
        except Exception as exc:
            message = exc.messages[0] if hasattr(exc, 'messages') else str(exc)
            errors['master'] = message

        try:
            exclude_id = self.instance.pk if self.instance else None
            validate_unique_review(user, master, exclude_id)
        except Exception as exc:
            message = exc.messages[0] if hasattr(exc, 'messages') else str(exc)
            errors['non_field_errors'] = message

        if errors:
            raise serializers.ValidationError(errors)
        return attrs
