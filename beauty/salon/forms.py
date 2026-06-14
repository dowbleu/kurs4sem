from __future__ import annotations

from typing import Any

from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.models import User as DjangoUser
from django.core.exceptions import ValidationError
from .models import Booking, User, Master, Service
from .validators import (
    validate_future_datetime,
    validate_master_provides_service,
    validate_no_double_booking,
)


class CustomUserCreationForm(UserCreationForm):
    """Форма регистрации пользователя"""
    email = forms.EmailField(required=True, label='Email')
    first_name = forms.CharField(max_length=150, required=True, label='Имя')
    
    class Meta:
        model = DjangoUser
        fields = ('username', 'first_name', 'email', 'password1', 'password2')
        labels = {
            'username': 'Логин',
            'first_name': 'Имя',
            'email': 'Email',
        }
    
    def clean_email(self) -> str | None:
        """
        Валидация email: проверка уникальности.

        Returns:
            Очищенный email или None.
        """
        email = self.cleaned_data.get('email')
        if email:
            if User.objects.filter(email=email).exists():
                raise forms.ValidationError(
                    "Пользователь с таким email уже зарегистрирован. Используйте другой email или войдите в систему."
                )
                
            if DjangoUser.objects.filter(email=email).exists():
                raise forms.ValidationError(
                    "Пользователь с таким email уже зарегистрирован. Используйте другой email или войдите в систему."
                )
        return email
    
    def clean_first_name(self):
        """Валидация имени: проверка на пустоту и минимальную длину"""
        first_name = self.cleaned_data.get('first_name')
        if first_name:
            first_name = first_name.strip()
            if len(first_name) < 2:
                raise forms.ValidationError(
                    "Имя должно содержать минимум 2 символа."
                )
            if not first_name.replace(' ', '').replace('-', '').isalpha():
                raise forms.ValidationError(
                    "Имя может содержать только буквы, пробелы и дефисы."
                )
        return first_name
    
    def save(self, commit: bool = True) -> DjangoUser:
        """
        Сохраняет Django-пользователя и создаёт salon.User.

        Args:
            commit: Сохранять ли в БД сразу.

        Returns:
            Созданный Django-пользователь.
        """
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.first_name = self.cleaned_data['first_name']
        if commit:
            user.save()
            # Создаем запись в модели User
            User.objects.create(
                name=user.first_name,
                email=user.email,
                role='client'
            )
        return user


class BookingForm(forms.ModelForm):
    """Форма для создания и редактирования записи"""
    
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        # Если пользователь не админ, скрываем поле статуса
        if self.user and not self.user.is_staff:
            if 'status' in self.fields:
                del self.fields['status']
        
        # Если пользователь авторизован, автоматически выбираем его из модели User
        if self.user and self.user.is_authenticated:
            try:
                salon_user = User.objects.get(email=self.user.email)
                self.fields['user'].initial = salon_user
                # Делаем поле скрытым для обычных пользователей, видимым только для админов
                if not self.user.is_staff:
                    self.fields['user'].widget = forms.HiddenInput()
            except User.DoesNotExist:
                # Если пользователь не найден в модели User, скрываем поле для обычных пользователей
                if not self.user.is_staff:
                    self.fields['user'].widget = forms.HiddenInput()
    
    class Meta:
        model = Booking
        fields = ['user', 'master', 'service', 'appointment_datetime', 'status']
        widgets = {
            'appointment_datetime': forms.DateTimeInput(
                attrs={
                    'type': 'datetime-local',
                    'class': 'form-control'
                }
            ),
            'user': forms.Select(attrs={'class': 'form-control'}),
            'master': forms.Select(attrs={'class': 'form-control'}),
            'service': forms.Select(attrs={'class': 'form-control'}),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }
        labels = {
            'user': 'Пользователь',
            'master': 'Мастер',
            'service': 'Услуга',
            'appointment_datetime': 'Дата и время записи',
            'status': 'Статус',
        }
    
    def clean_appointment_datetime(self):
        """BL-01: дата записи должна быть в будущем"""
        appointment_datetime = self.cleaned_data.get('appointment_datetime')
        if appointment_datetime:
            try:
                return validate_future_datetime(appointment_datetime)
            except ValidationError as exc:
                raise forms.ValidationError(exc.messages[0])
        return appointment_datetime

    def clean(self):
        """BL-02, BL-03: мастер оказывает услугу, нет двойной записи"""
        cleaned_data = super().clean()
        master = cleaned_data.get('master')
        service = cleaned_data.get('service')
        appointment_datetime = cleaned_data.get('appointment_datetime')

        try:
            validate_master_provides_service(master, service)
        except ValidationError as exc:
            self.add_error('service', exc.messages[0])

        exclude_id = self.instance.pk if self.instance and self.instance.pk else None
        try:
            validate_no_double_booking(master, appointment_datetime, exclude_id)
        except ValidationError as exc:
            self.add_error('appointment_datetime', exc.messages[0])

        return cleaned_data


class BookingStatusUpdateForm(forms.ModelForm):
    """Форма для изменения статуса записи (только для админа)"""
    
    class Meta:
        model = Booking
        fields = ['status']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-control'}),
        }
        labels = {
            'status': 'Статус',
        }
