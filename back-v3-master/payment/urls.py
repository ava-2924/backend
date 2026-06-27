from django.urls import path
from .views import (
    PaymentInitiateAPIView,
    PaymentVerifyAPIView,
    PaymentCheckStatusAPIView,
    PaymentListAPIView,
    PaymentDetailAPIView
)

app_name = 'payment'

urlpatterns = [
    path('initiate/', PaymentInitiateAPIView.as_view(), name='payment-initiate'),
    path('verify/', PaymentVerifyAPIView.as_view(), name='payment-verify'),
    path('check-status/', PaymentCheckStatusAPIView.as_view(), name='payment-check-status'),
    path('list/', PaymentListAPIView.as_view(), name='payment-list'),
    path('<str:payment_id>/', PaymentDetailAPIView.as_view(), name='payment-detail'),
]

