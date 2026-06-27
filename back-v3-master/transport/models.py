from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from locations.models import City
from core.models import TimeStampedModel


# transport/models.py

class TransportType(models.TextChoices):
    FLIGHT = 'flight', 'Flight'
    BUS = 'bus', 'Bus'
    TRAIN = 'train', 'Train'
    FERRY = 'ferry', 'Ferry'
    PRIVATE_CAR = 'private_car', 'Private Car'
    # add more if needed


class TransportCompany(TimeStampedModel):  # was Airline
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=10, blank=True)  # e.g. TK, QR, Greyhound
    transport_type = models.CharField(max_length=20, choices=TransportType.choices)
    website = models.URLField(blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} ({self.get_transport_type_display()})"


class TransportRoute(TimeStampedModel):  # was Flight
    company = models.ForeignKey(TransportCompany, on_delete=models.CASCADE, related_name='routes')
    route_number = models.CharField(max_length=20, blank=True, help_text="e.g. TK1863, Bus #45")
    
    origin = models.ForeignKey(City, on_delete=models.CASCADE, related_name='outbound_routes')
    destination = models.ForeignKey(City, on_delete=models.CASCADE, related_name='inbound_routes')
    
    departure_time = models.TimeField(help_text="Typical departure time")
    arrival_time = models.TimeField(null=True, blank=True)
    duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    
    transport_type = models.CharField(max_length=20, choices=TransportType.choices)
    
    base_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    capacity = models.PositiveIntegerField(null=True, blank=True)
    
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ['company', 'route_number', 'transport_type']
        verbose_name = "Transport Route"
        verbose_name_plural = "Transport Routes"

    def __str__(self):
        num = self.route_number or "#?"
        return f"{self.company.code}{num}: {self.origin} → {self.destination}"


