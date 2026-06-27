from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone
from decimal import Decimal
from core.models import TimeStampedModel


class Order(TimeStampedModel):
    """
    Main order model that can contain mixed hotel and flight bookings
    """
    ORDER_STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('CONFIRMED', 'Confirmed'),
        ('PAID', 'Paid'),
        ('CANCELLED', 'Cancelled'),
        ('COMPLETED', 'Completed'),
        ('REFUNDED', 'Refunded'),
    ]
    
    PAYMENT_STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('PAID', 'Paid'),
        ('FAILED', 'Failed'),
        ('REFUNDED', 'Refunded'),
        ('PARTIAL_REFUND', 'Partial Refund'),
    ]
    
    # Order identification
    order_number = models.CharField(
        max_length=50, 
        unique=True,
        help_text="Unique order number (auto-generated)"
    )
    user = models.ForeignKey(
        'users.CustomUser',
        on_delete=models.CASCADE,
        related_name='orders',
        help_text="User who placed the order"
    )
    
    # Customer type for different user categories
    CUSTOMER_TYPE_CHOICES = [
        ('INDIVIDUAL', 'Individual'),
        ('BUSINESS', 'Business'),
        ('AGENCY', 'Travel Agency'),
        ('CORPORATE', 'Corporate'),
        ('GROUP', 'Group Booking'),
    ]
    
    customer_type = models.CharField(
        max_length=20,
        choices=CUSTOMER_TYPE_CHOICES,
        default='INDIVIDUAL',
        help_text="Type of customer placing the order"
    )
    
    # Order status
    status = models.CharField(
        max_length=20,
        choices=ORDER_STATUS_CHOICES,
        default='PENDING',
        help_text="Current order status"
    )
    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default='PENDING',
        help_text="Payment status"
    )
    
    # Pricing
    subtotal = models.DecimalField(
        max_digits=20,
        decimal_places=2,
        default=0.00,
        help_text="Subtotal before taxes and fees (in IRR)"
    )
    tax_amount = models.DecimalField(
        max_digits=20,
        decimal_places=2,
        default=0.00,
        help_text="Total tax amount (in IRR)"
    )
    service_fee = models.DecimalField(
        max_digits=20,
        decimal_places=2,
        default=0.00,
        help_text="Service fee amount (in IRR)"
    )
    total_amount = models.DecimalField(
        max_digits=20,
        decimal_places=2,
        default=0.00,
        help_text="Total order amount (in IRR)"
    )
    
    # Dates
    check_in_date = models.DateField(
        null=True,
        blank=True,
        help_text="Check-in date (for hotel bookings)"
    )
    check_out_date = models.DateField(
        null=True,
        blank=True,
        help_text="Check-out date (for hotel bookings)"
    )
    departure_date = models.DateField(
        null=True,
        blank=True,
        help_text="Departure date (for flight bookings)"
    )
    
    # Customer information
    customer_name = models.CharField(
        max_length=255,
        help_text="Customer's full name"
    )
    customer_email = models.EmailField(
        blank=True,
        null=True,
        help_text="Customer's email address (optional)"
    )
    customer_phone = models.CharField(
        max_length=20,
        blank=True,
        help_text="Customer's phone number"
    )
    
    # Tour Package relationships (for tour-based orders)
    tour_package = models.ForeignKey(
        'tour.TourPackage',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='orders',
        help_text="Tour package for this order (if applicable)"
    )
    departure = models.ForeignKey(
        'tour.Departure',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='orders',
        help_text="Departure for this order (if applicable)"
    )
    
    # Passenger information (for tour bookings)
    passengers = models.JSONField(
        default=list,
        blank=True,
        help_text="List of passenger information including name, age, gender, passport, etc."
    )
    contact_info = models.JSONField(
        default=dict,
        blank=True,
        help_text="Contact information including phone, email, address, etc."
    )
    emergency_contact = models.JSONField(
        default=dict,
        blank=True,
        help_text="Emergency contact information"
    )
    
    # Notes and metadata
    notes = models.TextField(
        blank=True,
        help_text="Order notes or special requests"
    )
    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional order metadata"
    )
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = "Order"
        verbose_name_plural = "Orders"
    
    def __str__(self):
        return f"Order {self.order_number} - {self.user.email} - {self.get_status_display()}"
    
    def save(self, *args, **kwargs):
        if not self.order_number:
            self.order_number = self.generate_order_number()
        
        # Auto-calculate total if not set (only if instance has a PK - meaning it's been saved before)
        # This prevents the error when creating a new order in admin panel
        if self.pk and self.total_amount == 0:
            self.calculate_totals()
        
        super().save(*args, **kwargs)
    
    def generate_order_number(self):
        """Generate unique order number"""
        import uuid
        timestamp = timezone.now().strftime('%Y%m%d')
        unique_id = str(uuid.uuid4())[:8].upper()
        return f"ORD-{timestamp}-{unique_id}"
    
    def calculate_totals(self):
        """Calculate order totals from order items"""
        hotel_items = self.hotel_items.all()
        flight_items = self.flight_items.all()
        
        # Calculate subtotal using Decimal to avoid type errors
        hotel_total = sum((item.total_price for item in hotel_items), Decimal('0'))
        flight_total = sum((item.total_price for item in flight_items), Decimal('0'))
        self.subtotal = hotel_total + flight_total
        
        # Calculate total (you can add tax and service fee logic here)
        self.total_amount = self.subtotal + self.tax_amount + self.service_fee
    
    @property
    def total_items(self):
        """Get total number of items in the order"""
        return self.hotel_items.count() + self.flight_items.count()
    
    @property
    def has_hotel_bookings(self):
        """Check if order contains hotel bookings"""
        return self.hotel_items.exists()
    
    @property
    def has_flight_bookings(self):
        """Check if order contains flight bookings"""
        return self.flight_items.exists()
    
    def clean(self):
        """Validate order data"""
        if self.check_in_date and self.check_out_date:
            if self.check_in_date >= self.check_out_date:
                raise ValidationError("Check-in date must be before check-out date.")
        
        # Validate that we have at least one item
        if not self.pk:  # Only validate for new orders
            return
        
        if not self.has_hotel_bookings and not self.has_flight_bookings:
            raise ValidationError("Order must contain at least one booking item.")


class OrderHotelItem(TimeStampedModel):
    """
    Hotel booking item within an order (tour-based only)
    Supports multiple room types via OrderHotelRoomType
    """
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='hotel_items',
        help_text="Order this item belongs to"
    )
    # Tour app hotel option (required)
    tour_hotel_option = models.ForeignKey(
        'tour.HotelOption',
        on_delete=models.CASCADE,
        related_name='order_items',
        help_text="Tour hotel option"
    )
    
    # Booking details
    check_in_date = models.DateField(
        help_text="Check-in date"
    )
    check_out_date = models.DateField(
        help_text="Check-out date"
    )
    rooms_count = models.PositiveIntegerField(
        default=1,
        help_text="Total number of rooms booked (sum of all room types)"
    )
    guests_count = models.PositiveIntegerField(
        default=1,
        help_text="Number of guests"
    )
    
    # Pricing
    nights_count = models.PositiveIntegerField(
        help_text="Number of nights"
    )
    total_price = models.DecimalField(
        max_digits=20,
        decimal_places=2,
        help_text="Total price for this hotel item (in IRR) - sum of all room types"
    )
    
    # Guest information
    guest_names = models.JSONField(
        default=list,
        blank=True,
        help_text="List of guest names"
    )
    special_requests = models.TextField(
        blank=True,
        help_text="Special requests for this booking"
    )
    
    class Meta:
        ordering = ['check_in_date']
        verbose_name = "Order Hotel Item"
        verbose_name_plural = "Order Hotel Items"
    
    def __str__(self):
        return f"{self.order.order_number} - {self.tour_hotel_option.hotel.name} ({self.check_in_date} to {self.check_out_date})"
    
    def save(self, *args, **kwargs):
        # Calculate nights count
        self.nights_count = (self.check_out_date - self.check_in_date).days
        
        # Total price is calculated from room types, so don't calculate here
        # It will be set when room types are created
        
        super().save(*args, **kwargs)
    
    def clean(self):
        """Validate hotel booking item"""
        if self.check_in_date and self.check_out_date:
            if self.check_in_date >= self.check_out_date:
                raise ValidationError("Check-in date must be before check-out date.")


class OrderHotelRoomType(TimeStampedModel):
    """
    Room type within an order hotel item.
    Each OrderHotelItem can have multiple room types with different counts.
    """
    hotel_item = models.ForeignKey(
        OrderHotelItem,
        on_delete=models.CASCADE,
        related_name='room_types',
        help_text="Hotel item this room type belongs to"
    )
    # Hotel option room type (required)
    hotel_option_room_type = models.ForeignKey(
        'tour.HotelOptionRoomType',
        on_delete=models.CASCADE,
        related_name='order_room_types',
        help_text="Hotel option room type"
    )
    
    # Room details
    count = models.PositiveIntegerField(
        default=1,
        help_text="Number of rooms of this type"
    )
    
    # Pricing
    unit_price = models.DecimalField(
        max_digits=20,
        decimal_places=2,
        help_text="Price per room per night (in IRR)"
    )
    total_price = models.DecimalField(
        max_digits=20,
        decimal_places=2,
        help_text="Total price for this room type (count * unit_price * nights)"
    )
    
    class Meta:
        ordering = ['hotel_item', 'hotel_option_room_type']
        verbose_name = "Order Hotel Room Type"
        verbose_name_plural = "Order Hotel Room Types"
        unique_together = [('hotel_item', 'hotel_option_room_type')]
    
    def __str__(self):
        return f"{self.hotel_item.order.order_number} - {self.hotel_option_room_type.room_type.name} (x{self.count})"
    
    def save(self, *args, **kwargs):
        # Calculate total price: count * unit_price * nights
        # Only auto-calculate if total_price is not already set (allows manual override)
        if self.hotel_item and (self.total_price is None or self.total_price == 0):
            nights = self.hotel_item.nights_count
            self.total_price = Decimal(str(self.unit_price)) * Decimal(str(self.count)) * Decimal(str(nights))
        
        super().save(*args, **kwargs)


class OrderFlightItem(TimeStampedModel):
    """
    Flight booking item within an order (tour-based only)
    """
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='flight_items',
        help_text="Order this item belongs to"
    )
    # Tour app flight option (required)
    tour_flight_option = models.ForeignKey(
        'tour.FlightOption',
        on_delete=models.CASCADE,
        related_name='order_items',
        help_text="Tour flight option"
    )
    
    # Booking details
    departure_date = models.DateField(
        help_text="Departure date"
    )
    passengers_count = models.PositiveIntegerField(
        default=1,
        help_text="Number of passengers"
    )
    
    # Pricing
    unit_price = models.DecimalField(
        max_digits=20,
        decimal_places=2,
        help_text="Price per seat (in IRR)"
    )
    total_price = models.DecimalField(
        max_digits=20,
        decimal_places=2,
        help_text="Total price for this flight item (in IRR)"
    )
    
    # Passenger information
    passenger_names = models.JSONField(
        default=list,
        help_text="List of passenger names"
    )
    seat_preferences = models.JSONField(
        default=list,
        blank=True,
        help_text="Seat preferences for each passenger"
    )
    special_requests = models.TextField(
        blank=True,
        help_text="Special requests for this booking"
    )
    
    class Meta:
        ordering = ['departure_date']
        verbose_name = "Order Flight Item"
        verbose_name_plural = "Order Flight Items"
    
    def __str__(self):
        if self.tour_flight_option:
            routes = self.tour_flight_option.routes.all()
            if routes.exists():
                route = routes.first()
                code = route.company.code if route.company and route.company.code else ''
                num = route.route_number or ''
                count = routes.count()
                if count > 1:
                    return f"{self.order.order_number} - {code}{num} (+{count-1} more) ({self.departure_date})"
                return f"{self.order.order_number} - {code}{num} ({self.departure_date})"
        return f"{self.order.order_number} - Flight Option ({self.departure_date})"
    
    def save(self, *args, **kwargs):
        # Calculate total price
        self.total_price = self.unit_price * self.passengers_count
        
        super().save(*args, **kwargs)
    
    def clean(self):
        """Validate flight booking item"""
        # Tour-based orders don't need additional validation here
        # The tour app models handle their own validation
        pass