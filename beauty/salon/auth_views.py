"""API-представления аутентификации по токену."""

from __future__ import annotations

from typing import Any

from rest_framework.authtoken.models import Token
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from salon.validators import get_salon_user_for_django_user


class ObtainAuthTokenView(ObtainAuthToken):
    """Получение auth-токена по логину и паролю (без CSRF)."""

    permission_classes = [AllowAny]

    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        """
        Выдаёт auth-токен по логину и паролю.

        Args:
            request: HTTP-запрос с username и password.

        Returns:
            JSON с token, username, is_staff и salon_user_id.
        """
        serializer = self.serializer_class(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']
        token, _created = Token.objects.get_or_create(user=user)
        salon_user = get_salon_user_for_django_user(user, create_if_missing=True)
        return Response({
            'token': token.key,
            'username': user.username,
            'is_staff': user.is_staff,
            'salon_user_id': salon_user.user_id if salon_user else None,
        })


class LogoutTokenView(APIView):
    """Удаление токена (выход из API)."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        """
        Удаляет токен текущего пользователя.

        Args:
            request: Аутентифицированный HTTP-запрос.

        Returns:
            Сообщение об успешном выходе.
        """
        Token.objects.filter(user=request.user).delete()
        return Response({'message': 'Token deleted'})
