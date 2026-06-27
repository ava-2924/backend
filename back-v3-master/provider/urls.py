from django.urls import path
from .views import (
    HotelRoomTypesAPIView,
    HotelRoomTypesV2APIView,
    HotelSearchAPIView,
    HotelSearchV2APIView,
    RoomAvailabilitySummaryAPIView,
    FilterableAmenitiesAPIView,
)

app_name = 'provider'

urlpatterns = [
    path('room-types/<int:hotel_id>/', HotelRoomTypesAPIView.as_view(), name='hotel-room-types'),
    path('room-types/v2/<int:hotel_id>/', HotelRoomTypesV2APIView.as_view(), name='hotel-room-types-v2'),
    path('hotel/', HotelSearchAPIView.as_view(), name='hotel-search'),
    path('hotel/v2/', HotelSearchV2APIView.as_view(), name='hotel-search-v2'),
    path('room-availability-summary/', RoomAvailabilitySummaryAPIView.as_view(), name='room-availability-summary'),
    path('amenities/', FilterableAmenitiesAPIView.as_view(), name='filterable-amenities'),
]
