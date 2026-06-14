from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .viewsets import BookingViewSet, MasterViewSet, ServiceViewSet, ReviewViewSet
from .auth_views import ObtainAuthTokenView, LogoutTokenView

router = DefaultRouter()
router.register(r'bookings', BookingViewSet, basename='booking')
router.register(r'masters', MasterViewSet, basename='master')
router.register(r'services', ServiceViewSet, basename='service')
router.register(r'reviews', ReviewViewSet, basename='review')

urlpatterns = [
    path('auth/token/', ObtainAuthTokenView.as_view(), name='api-token'),
    path('auth/logout/', LogoutTokenView.as_view(), name='api-logout'),
    path('', include(router.urls)),
]
