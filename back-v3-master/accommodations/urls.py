from django.urls import path
from .views import HotelRoomTypesAPIView, HotelSearchAPIView, SimpleHotelRoomTypesAPIView

urlpatterns = [
    path('room-types/<int:hotel_id>/', HotelRoomTypesAPIView.as_view(), name='hotel-room-types'),
    path('room-types-simple/<int:hotel_id>/', SimpleHotelRoomTypesAPIView.as_view(), name='hotel-room-types-simple'),
    path('hotel/', HotelSearchAPIView.as_view(), name='hotel-search'),
]