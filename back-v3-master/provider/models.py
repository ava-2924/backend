from django.db import models
from core.models import TimeStampedModel
from accommodations.models import Hotel, RoomType


class Provider(TimeStampedModel):
    """
    Provider/Agency model - represents travel agencies that provide hotel rooms
    """
    name = models.CharField(max_length=200, unique=True)
    description = models.TextField(blank=True)
    stars = models.FloatField(default=0.0, help_text="Provider rating (0-5 stars)")
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=20, blank=True)
    website = models.URLField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.stars}★)"


class ProviderHotelOffering(TimeStampedModel):
    """
    Provider's hotel room offering with date range availability
    This represents: "Provider X offers Y rooms of RoomType Z from Hotel A from Date1 to Date2"
    """
    provider = models.ForeignKey(
        Provider, 
        on_delete=models.CASCADE, 
        related_name='hotel_offerings'
    )
    hotel = models.ForeignKey(
        Hotel, 
        on_delete=models.CASCADE, 
        related_name='provider_offerings'
    )
    room_type = models.ForeignKey(
        RoomType,
        on_delete=models.CASCADE,
        related_name='provider_offerings'
    )
    start_date = models.DateField(help_text="Start date of availability period")
    end_date = models.DateField(help_text="End date of availability period")
    available_rooms = models.PositiveIntegerField(
        help_text="Number of rooms available during this period"
    )
    price_per_night = models.DecimalField(
        max_digits=10, 
        decimal_places=2,
        help_text="Provider's price per night"
    )
    services = models.JSONField(
        default=dict, 
        blank=True,
        help_text="Additional services provided (e.g., {'breakfast': true, 'airport_transfer': true})"
    )
    commission_rate = models.DecimalField(
        max_digits=5, 
        decimal_places=2, 
        default=0.00,
        help_text="Provider's commission rate (%)"
    )
    max_duration_nights = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Maximum number of nights that rooms can be reserved (leave empty for no limit)"
    )
    refundable = models.BooleanField(
        default=True,
        help_text="Whether this room reservation can be refunded"
    )
    sponsored = models.BooleanField(
        default=False,
        help_text="Whether this offering is sponsored/promoted"
    )
    currency = models.CharField(
        max_length=10,
        default='تومان',
        help_text="Currency for this offering (e.g., 'تومان', 'USD', 'EUR')"
    )
    is_active = models.BooleanField(default=True)
    
    # SEO fields for provider-specific hotel offering
    seo_title = models.CharField(
        max_length=200, 
        blank=True, 
        verbose_name='SEO Title',
        help_text='SEO title for this specific hotel offering'
    )
    seo_description = models.TextField(
        blank=True, 
        verbose_name='SEO Description',
        help_text='SEO description for this specific hotel offering'
    )
    seo_keywords = models.JSONField(
        default=list, 
        blank=True, 
        verbose_name='SEO Keywords',
        help_text='SEO keywords as a list (e.g., ["hotel istanbul", "bosphorus view", "provider specific"])'
    )

    class Meta:
        ordering = ['provider', 'hotel', 'room_type', 'start_date']
        unique_together = ['provider', 'hotel', 'room_type', 'start_date', 'end_date']
        verbose_name = "Provider Hotel Offering"
        verbose_name_plural = "Provider Hotel Offerings"

    def __str__(self):
        return f"{self.provider.name} → {self.hotel.name} ({self.room_type.name}) from {self.start_date} to {self.end_date}: {self.available_rooms} rooms"

    def get_price(self):
        """Get the effective price per night"""
        return self.price_per_night
    
    def clean(self):
        from django.core.exceptions import ValidationError
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValidationError("Start date cannot be after end date.")
        
        # Validate max_duration_nights
        if self.max_duration_nights is not None and self.max_duration_nights <= 0:
            raise ValidationError("Maximum duration nights must be greater than 0.")
        
        # Validate that max_duration_nights doesn't exceed the offering period
        if (self.max_duration_nights is not None and 
            self.start_date and self.end_date and 
            self.max_duration_nights > self.duration_days):
            raise ValidationError(
                f"Maximum duration nights ({self.max_duration_nights}) cannot exceed the offering period ({self.duration_days} days)."
            )
    
    @property
    def duration_days(self):
        """Calculate the number of days in this offering period"""
        if self.start_date and self.end_date:
            return (self.end_date - self.start_date).days + 1
        return 0
    
    @property
    def total_price(self):
        """Calculate total price for the entire period"""
        return self.price_per_night * self.duration_days
    
    @property
    def max_duration_display(self):
        """Display the maximum duration in a user-friendly format"""
        if self.max_duration_nights is None:
            return "No limit"
        elif self.max_duration_nights == 1:
            return "1 night"
        else:
            return f"{self.max_duration_nights} nights"
    
    @property
    def refundable_display(self):
        """Display the refundable status in a user-friendly format"""
        return "Yes" if self.refundable else "No"
    
    @property
    def seo(self):
        """Get SEO data as a dictionary"""
        return {
            'title': self.seo_title or f"{self.hotel.name} - {self.provider.name} - رزرو هتل",
            'description': self.seo_description or f"رزرو هتل {self.hotel.name} از طریق {self.provider.name} در {self.hotel.location}",
            'keywords': self.seo_keywords or []
        }


class RecurrenceType(models.TextChoices):
    """Recurrence patterns for flight offerings"""
    DAILY = 'DAILY', 'Every Day'
    WEEKLY = 'WEEKLY', 'Specific Days of Week'
    CUSTOM = 'CUSTOM', 'Custom Schedule'


class ProviderFlightOffering(TimeStampedModel):
    """
    Provider's flight offering with date range availability and recurrence
    This represents: "Provider X offers Y seats on Flight Z from Date1 to Date2"
    Supports daily or weekly (specific days) recurrence patterns
    """
    provider = models.ForeignKey(
        Provider, 
        on_delete=models.CASCADE, 
        related_name='flight_offerings'
    )
    route = models.ForeignKey(
        'transport.TransportRoute',
        on_delete=models.CASCADE,
        related_name='provider_offerings'
    )
    start_date = models.DateField(help_text="Start date of availability period")
    end_date = models.DateField(help_text="End date of availability period")
    
    # Recurrence settings
    recurrence_type = models.CharField(
        max_length=10,
        choices=RecurrenceType.choices,
        default=RecurrenceType.DAILY,
        help_text="How often this flight is available: Daily or Specific days of week"
    )
    days_of_week = models.JSONField(
        default=list,
        blank=True,
        help_text="Days of week when flight operates (0=Monday, 6=Sunday). Example: [0,2,4] for Mon, Wed, Fri. Empty list = all days"
    )
    
    available_seats = models.PositiveIntegerField(
        help_text="Number of seats available during this period"
    )
    price_per_seat = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Provider's price per seat"
    )
    services = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional services (e.g., {'baggage': '2x23kg', 'meal': true, 'seat_selection': true})"
    )
    commission_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0.00,
        help_text="Provider's commission rate (%)"
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['provider', 'route', 'start_date']
        unique_together = ['provider', 'route', 'start_date', 'end_date']
        verbose_name = "Provider Route Offering"
        verbose_name_plural = "Provider Route Offerings"

    def __str__(self):
        return f"{self.provider.name} → {self.route} from {self.start_date} to {self.end_date}: {self.available_seats} seats"

    def get_price(self):
        """Get the effective price per seat"""
        return self.price_per_seat
    
    def clean(self):
        from django.core.exceptions import ValidationError
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValidationError("Start date cannot be after end date.")
        
        # Validate days_of_week
        if self.recurrence_type == RecurrenceType.WEEKLY:
            if not self.days_of_week or not isinstance(self.days_of_week, list):
                raise ValidationError("Days of week must be specified for weekly recurrence (e.g., [0,2,4] for Mon, Wed, Fri)")
            
            # Validate day numbers
            for day in self.days_of_week:
                if not isinstance(day, int) or day < 0 or day > 6:
                    raise ValidationError("Days of week must be integers between 0 (Monday) and 6 (Sunday)")
    
    def operates_on_date(self, check_date):
        """
        Check if this offering operates on a specific date
        Returns True if the flight is available on the given date based on recurrence pattern
        """
        # Check if date is within the offering period
        if check_date < self.start_date or check_date > self.end_date:
            return False
        
        # Check recurrence pattern
        if self.recurrence_type == RecurrenceType.DAILY:
            # Operates every day in the period
            return True
        
        elif self.recurrence_type == RecurrenceType.WEEKLY:
            # Operates on specific days of the week
            if not self.days_of_week:
                # Empty list means all days (backwards compatibility)
                return True
            
            # Check if the date's weekday is in the list
            # Python's weekday(): 0=Monday, 6=Sunday
            return check_date.weekday() in self.days_of_week
        
        elif self.recurrence_type == RecurrenceType.CUSTOM:
            # For custom schedules, default to daily
            # You can extend this for more complex patterns
            return True
        
        return False
    
    @property
    def recurrence_display(self):
        """Display the recurrence pattern in a user-friendly format"""
        if self.recurrence_type == RecurrenceType.DAILY:
            return "Every day"
        elif self.recurrence_type == RecurrenceType.WEEKLY and self.days_of_week:
            day_names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
            persian_days = ['دوشنبه', 'سه‌شنبه', 'چهارشنبه', 'پنج‌شنبه', 'جمعه', 'شنبه', 'یکشنبه']
            selected_days = [persian_days[day] for day in sorted(self.days_of_week)]
            return f"Every {', '.join(selected_days)}"
        else:
            return "Custom schedule"
    
    @property
    def duration_days(self):
        """Calculate the number of days in this offering period"""
        if self.start_date and self.end_date:
            return (self.end_date - self.start_date).days + 1
        return 0
    
    @property
    def operating_days_count(self):
        """Calculate the number of days this flight actually operates based on recurrence"""
        if not self.start_date or not self.end_date:
            return 0
        
        if self.recurrence_type == RecurrenceType.DAILY:
            return self.duration_days
        
        elif self.recurrence_type == RecurrenceType.WEEKLY and self.days_of_week:
            # Count how many times the specified days occur in the period
            from datetime import timedelta
            count = 0
            current_date = self.start_date
            while current_date <= self.end_date:
                if current_date.weekday() in self.days_of_week:
                    count += 1
                current_date += timedelta(days=1)
            return count
        
        return self.duration_days
    
    @property
    def total_price_for_period(self):
        """Calculate total price for all seats for actual operating days"""
        return self.price_per_seat * self.available_seats * self.operating_days_count
