from django.urls import path
from .views import FlightSearchAPIView

app_name = 'transport'

urlpatterns = [
    path('flight-search/', FlightSearchAPIView.as_view(), name='flight-search'),
]
