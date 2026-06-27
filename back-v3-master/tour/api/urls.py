from django.urls import path

from .apis import (
    TourHotelSearchView,
    HotelRoomsView,
    HotelRoomsViewV2,
    TourFlightOptionsView,
    BookingSessionSummaryView,
    RoomSelectionSaveView,
    FlightSelectionSaveView,
    PassengerInfoSaveView,
)

urlpatterns = [
    path(
        "search/hotels/",
        TourHotelSearchView.as_view(),
        name="tour-hotels-search",
    ),
    path(
        "hotels/rooms/",
        HotelRoomsView.as_view(),
        name="hotel-rooms",
    ),
    path(
        "hotels/rooms/v2/",
        HotelRoomsViewV2.as_view(),
        name="hotel-rooms-v2",
    ),
    path(
        "flight-options/",
        TourFlightOptionsView.as_view(),
        name="tour-flight-options",
    ),
    # Session management endpoints
    path(
        "booking/session/summary/",
        BookingSessionSummaryView.as_view(),
        name="booking-session-summary",
    ),
    path(
        "booking/session/room/save/",
        RoomSelectionSaveView.as_view(),
        name="room-selection-save",
    ),
    path(
        "booking/session/flight/save/",
        FlightSelectionSaveView.as_view(),
        name="flight-selection-save",
    ),
    path(
        "booking/session/passenger/save/",
        PassengerInfoSaveView.as_view(),
        name="passenger-info-save",
    ),
]
