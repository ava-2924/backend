from django.db import models
from django.utils.text import slugify
from core.models import TimeStampedModel
from locations.models import City
from accommodations.models import Hotel, RoomType
from transport.models import TransportRoute
from .validators import validate_jalali_date


# Meal plan choices for hotel options
class MealPlan(models.TextChoices):
    """Meal service options for hotel bookings"""
    RO = 'RO', 'Room Only'
    BB = 'BB', 'Bed & Breakfast'
    HB = 'HB', 'Half Board'
    FB = 'FB', 'Full Board'
    AI = 'AI', 'All Inclusive'


class Agency(TimeStampedModel):
    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            idx = 1
            while Agency.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{idx}"
                idx += 1
            self.slug = slug
        super().save(*args, **kwargs)


class AgencyService(TimeStampedModel):
    """
    Agency service model for tour packages.
    Services that can be attached to tour packages.
    """
    name = models.CharField(
        max_length=255,
        help_text="Service name (e.g., 'Airport Transfer', 'Travel Insurance', 'Visa Assistance')",
        verbose_name="Service Name"
    )
    slug = models.SlugField(
        max_length=255,
        unique=True,
        blank=True,
        help_text="URL-friendly identifier for the service (auto-generated from name if not provided)",
        verbose_name="Slug"
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Agency Service"
        verbose_name_plural = "Agency Services"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            idx = 1
            while AgencyService.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{idx}"
                idx += 1
            self.slug = slug
        super().save(*args, **kwargs)


class TourPackage(TimeStampedModel):
    agency = models.ForeignKey(Agency, on_delete=models.CASCADE, related_name="tour_packages")
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True, blank=True)
    total_nights = models.PositiveSmallIntegerField()
    #thumbnail_url = models.URLField(blank=True)
    origin = models.ManyToManyField(
        City,
        related_name="tour_packages_origin",
        blank=True,
        help_text="Origin cities for this tour package (can select multiple)",
        verbose_name="Origin"
    )
    required_documents = models.TextField(max_length=500)
    agency_services = models.ManyToManyField(
        AgencyService,
        through='TourPackageAgencyService',
        related_name="tour_packages",
        blank=True,
        help_text="Agency services available for this tour package",
        verbose_name="Agency Services"
    )
    cancelation_policy = models.TextField(max_length=500)
    extra_information = models.TextField(max_length=500)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.title)
            slug = base_slug
            idx = 1
            while TourPackage.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{idx}"
                idx += 1
            self.slug = slug
        super().save(*args, **kwargs)


class TourPackageAgencyService(TimeStampedModel):
    """
    Intermediate model for the relationship between TourPackage and AgencyService.
    Allows each tour package to specify which services should be shown in the hotel search API.
    """
    tour_package = models.ForeignKey(
        TourPackage,
        on_delete=models.CASCADE,
        related_name="package_agency_services",
        help_text="Tour package this service belongs to"
    )
    agency_service = models.ForeignKey(
        AgencyService,
        on_delete=models.CASCADE,
        related_name="package_agency_services",
        help_text="Agency service"
    )
    show_in_hotel_search_api = models.BooleanField(
        default=False,
        help_text="If checked, this service will be included in the tour/search/hotels API response for hotels associated with this tour package",
        verbose_name="Show in Hotel Search API"
    )

    class Meta:
        ordering = ["tour_package", "agency_service"]
        unique_together = [("tour_package", "agency_service")]
        verbose_name = "Tour Package Agency Service"
        verbose_name_plural = "Tour Package Agency Services"

    def __str__(self):
        return f"{self.tour_package.title} - {self.agency_service.name}"


class TourPackageStop(TimeStampedModel):
    package = models.ForeignKey(TourPackage, on_delete=models.CASCADE, related_name="stops")
    destination = models.ForeignKey(City, on_delete=models.PROTECT, related_name="package_stops")
    stop_order = models.PositiveSmallIntegerField()
    nights = models.PositiveSmallIntegerField()
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["package", "stop_order"]
        unique_together = [("package", "stop_order")]

    def __str__(self):
        return f"{self.package} – stop {self.stop_order}"


class Departure(TimeStampedModel):
    flight_option = models.ForeignKey('FlightOption', on_delete=models.CASCADE, related_name="departures")
    departure_date_jalali = models.CharField(
        max_length=10,
        validators=[validate_jalali_date],
        help_text="Jalali departure date in YYYY-MM-DD format (e.g., 1404-09-10)",
        verbose_name="Departure Date (Jalali)"
    )
    return_date_jalali = models.CharField(
        max_length=10,
        validators=[validate_jalali_date],
        help_text="Jalali return date in YYYY-MM-DD format (e.g., 1404-09-16)",
        verbose_name="Return Date (Jalali)"
    )
    month = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text="Month as integer (1-12)",
        verbose_name="Month"
    )
    seats_total = models.PositiveIntegerField()
    seats_booked = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["departure_date_jalali"]

    def __str__(self):
        return f"{self.flight_option} – {self.departure_date_jalali}"
    
    @property
    def package(self):
        """Convenience property to access package through flight_option.package"""
        return self.flight_option.package

    @property
    def seats_available(self):
        remaining = self.seats_total - self.seats_booked
        return remaining if remaining > 0 else 0
    
    def clean(self):
        """Additional validation for the model"""
        from django.core.exceptions import ValidationError
        
        # Validate that return date is after departure date (if both Jalali dates are provided)
        if (self.departure_date_jalali and self.departure_date_jalali.strip() and 
            self.return_date_jalali and self.return_date_jalali.strip()):
            try:
                dep_parts = self.departure_date_jalali.strip().split('-')
                ret_parts = self.return_date_jalali.strip().split('-')
                
                if len(dep_parts) == 3 and len(ret_parts) == 3:
                    dep_year, dep_month, dep_day = int(dep_parts[0]), int(dep_parts[1]), int(dep_parts[2])
                    ret_year, ret_month, ret_day = int(ret_parts[0]), int(ret_parts[1]), int(ret_parts[2])
                    
                    # Compare dates: year first, then month, then day
                    if (ret_year < dep_year or 
                        (ret_year == dep_year and ret_month < dep_month) or
                        (ret_year == dep_year and ret_month == dep_month and ret_day <= dep_day)):
                        raise ValidationError({
                            'return_date_jalali': 'Return date must be after departure date.'
                        })
            except (ValueError, IndexError):
                # If parsing fails, the field validator will catch it
                pass
        
        super().clean()


class FlightOption(TimeStampedModel):
    package = models.ForeignKey(TourPackage, on_delete=models.CASCADE, related_name="flight_options")
    routes = models.ManyToManyField(
        TransportRoute,
        related_name="flight_options",
        blank=True,
        help_text="Multiple route selections for this flight option"
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        route_count = self.routes.count()
        if route_count > 0:
            return f"Flight option for {self.package} ({route_count} route{'s' if route_count > 1 else ''})"
        return f"Flight option for {self.package}"


class HotelOption(TimeStampedModel):
    """
    Hotel option for a tour package stop.
    Supports multiple room types (via HotelOptionRoomType) and meal service options.
    Child/infant pricing is shared across all room types.
    """
    stop = models.ForeignKey(TourPackageStop, on_delete=models.CASCADE, related_name="hotel_options")
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name="hotel_options")
    meal_service = models.CharField(
        max_length=2,
        choices=MealPlan.choices,
        default=MealPlan.BB,
        help_text="Meal service option: RO (Room Only), BB (Bed & Breakfast), HB (Half Board), FB (Full Board), AI (All Inclusive)",
        verbose_name="Meal Service"
    )
    # Child/Infant pricing (shared across all room types)
    child_with_bed_irr = models.BigIntegerField(
        default=0,
        help_text="Price per child with bed (IRR)",
        verbose_name="Child with Bed Price (IRR)"
    )
    child_without_bed_irr = models.BigIntegerField(
        default=0,
        help_text="Price per child without bed (IRR)",
        verbose_name="Child without Bed Price (IRR)"
    )
    infant_irr = models.BigIntegerField(
        default=0,
        help_text="Price per infant (IRR)",
        verbose_name="Infant Price (IRR)"
    )

    class Meta:
        ordering = ["hotel__name"]
        verbose_name = "Hotel Option"
        verbose_name_plural = "Hotel Options"

    def __str__(self):
        room_type_count = self.room_types.count()
        meal_service_display = self.get_meal_service_display()
        return f"{self.hotel.name} ({room_type_count} room type{'s' if room_type_count != 1 else ''}, {meal_service_display})"


class HotelOptionRoomType(TimeStampedModel):
    """
    Room type configuration for a hotel option.
    Each HotelOption can have multiple room types, each with its own base price.
    """
    hotel_option = models.ForeignKey(
        HotelOption,
        on_delete=models.CASCADE,
        related_name="room_types",
        help_text="Hotel option this room type belongs to"
    )
    room_type = models.ForeignKey(
        RoomType,
        on_delete=models.CASCADE,
        related_name="hotel_option_room_types",
        help_text="Room type (e.g., Standard Twin, Deluxe Double)"
    )
    base_price_irr = models.BigIntegerField(
        help_text="Base price per room per night in IRR",
        verbose_name="Base Price (IRR)"
    )

    class Meta:
        ordering = ["hotel_option", "room_type"]
        unique_together = [("hotel_option", "room_type")]
        verbose_name = "Hotel Option Room Type"
        verbose_name_plural = "Hotel Option Room Types"

    def __str__(self):
        return f"{self.hotel_option.hotel.name} - {self.room_type.name} ({self.base_price_irr:,} IRR)"


class PriceMatrix(TimeStampedModel):
    departure = models.ForeignKey(Departure, on_delete=models.CASCADE, related_name="price_matrix")
    combo_key = models.JSONField()
    total_price_irr = models.BigIntegerField()

    class Meta:
        unique_together = [("departure", "combo_key")]

    def __str__(self):
        return f"{self.departure} – {self.total_price_irr}"