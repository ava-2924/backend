from django.urls import path
from .views import OrderListAPIView, OrderDetailAPIView, TourOrderCreateAPIView

urlpatterns = [
    path('create/', TourOrderCreateAPIView.as_view(), name='order-create'),
    path('list/', OrderListAPIView.as_view(), name='order-list'),
    path('<int:id>/', OrderDetailAPIView.as_view(), name='order-detail'),
]



