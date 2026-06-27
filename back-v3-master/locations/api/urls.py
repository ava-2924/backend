from django.urls import path
from .views import CountryListAPIView, CityListAPIView, AreaListAPIView

app_name = 'locations'

urlpatterns = [
    path('countries/', CountryListAPIView.as_view(), name='country-list'),
    path('cities/', CityListAPIView.as_view(), name='city-list'),
    path('areas/', AreaListAPIView.as_view(), name='area-list'),
]