from django.db import models
from django.utils.text import slugify
from autoslug import AutoSlugField
from core.models import TimeStampedModel  # Assuming you have this base in core

class Country(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    iso_code = models.CharField(max_length=3, unique=True)  # e.g., 'US'
    slug = AutoSlugField(populate_from='name', unique=True, editable=True)

    class Meta:
        verbose_name_plural = 'Countries'
        ordering = ['name']

    def __str__(self):
        return self.name

class City(TimeStampedModel):
    name = models.CharField(max_length=100)
    country = models.ForeignKey(Country, on_delete=models.CASCADE, related_name='cities')
    slug = AutoSlugField(populate_from='name', unique_with='country__slug', editable=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    class Meta:
        unique_together = ['name', 'country']
        ordering = ['name']

    def __str__(self):
        return f"{self.name}, {self.country.name}"

    def save(self, *args, **kwargs):
        if not self.latitude or not self.longitude:
            try:
                from core.utils import geocode_location
                result = geocode_location(f"{self.name}, {self.country.name}")
                if result:
                    self.latitude = result['lat']
                    self.longitude = result['lng']
            except Exception:
                # If geocoding fails, leave coordinates as None
                pass
        super().save(*args, **kwargs)

class Area(TimeStampedModel):
    name = models.CharField(max_length=100)
    city = models.ForeignKey(City, on_delete=models.CASCADE, related_name='areas')
    slug = AutoSlugField(populate_from='name', unique_with='city__slug', editable=True)
    description = models.TextField(blank=True)

    class Meta:
        unique_together = ['name', 'city']
        ordering = ['name']

    def __str__(self):
        return f"{self.name}, {self.city.name}"

class Neighborhood(TimeStampedModel):
    """More granular location than Area - specific neighborhoods within cities"""
    name = models.CharField(max_length=100)
    city = models.ForeignKey(City, on_delete=models.CASCADE, related_name='neighborhoods')
    area = models.ForeignKey(Area, on_delete=models.SET_NULL, null=True, blank=True, related_name='neighborhoods')
    slug = AutoSlugField(populate_from='name', unique_with='city__slug', editable=True)
    description = models.TextField(blank=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    
    class Meta:
        unique_together = ['name', 'city']
        ordering = ['name']
        verbose_name = 'Neighborhood'
        verbose_name_plural = 'Neighborhoods'

    def __str__(self):
        return f"{self.name}, {self.city.name}"
    
    def save(self, *args, **kwargs):
        if not self.latitude or not self.longitude:
            try:
                from core.utils import geocode_location
                location_string = f"{self.name}, {self.city.name}"
                if self.area:
                    location_string = f"{self.name}, {self.area.name}, {self.city.name}"
                result = geocode_location(location_string)
                if result:
                    self.latitude = result['lat']
                    self.longitude = result['lng']
            except Exception:
                # If geocoding fails, leave coordinates as None
                pass
        super().save(*args, **kwargs)