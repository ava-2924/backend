from django.contrib import admin
from django import forms
from django.db import models
from django.utils.html import format_html
from django.urls import reverse
from django.utils.safestring import mark_safe
from .models import Order, OrderHotelItem, OrderHotelRoomType, OrderFlightItem


# =============================================================================
# ORDER ADMIN
# =============================================================================

class OrderHotelRoomTypeInline(admin.TabularInline):
    """Inline for room types within a hotel item"""
    model = OrderHotelRoomType
    extra = 0
    fields = ['hotel_option_room_type', 'room_type_name', 'bed_configuration', 'count', 'unit_price', 'total_price']
    readonly_fields = ['room_type_name', 'bed_configuration', 'total_price']
    
    def room_type_name(self, obj):
        """Display room type name"""
        if obj.hotel_option_room_type and obj.hotel_option_room_type.room_type:
            return obj.hotel_option_room_type.room_type.name
        return '-'
    room_type_name.short_description = 'Room Type'
    
    def bed_configuration(self, obj):
        """Display bed configuration"""
        if obj.hotel_option_room_type and obj.hotel_option_room_type.room_type:
            return obj.hotel_option_room_type.room_type.bed_configuration or '-'
        return '-'
    bed_configuration.short_description = 'Bed Config'


class OrderHotelItemInline(admin.TabularInline):
    """Inline for hotel items in an order"""
    model = OrderHotelItem
    extra = 0
    fields = [
        'tour_hotel_option', 'check_in_date', 'check_out_date', 
        'rooms_count', 'guests_count', 'nights_count', 'total_price'
    ]
    readonly_fields = ['nights_count', 'total_price']
    
    def get_formset(self, request, obj=None, **kwargs):
        formset = super().get_formset(request, obj, **kwargs)
        return formset


class OrderFlightItemInline(admin.TabularInline):
    """Inline for flight items in an order"""
    model = OrderFlightItem
    extra = 0
    fields = [
        'tour_flight_option', 'departure_date', 'passengers_count', 
        'unit_price', 'total_price'
    ]
    readonly_fields = ['total_price']
    
    def get_formset(self, request, obj=None, **kwargs):
        formset = super().get_formset(request, obj, **kwargs)
        return formset


class OrderAdminForm(forms.ModelForm):
    """Custom form for Order with validation and Gregorian date pickers"""
    
    class Meta:
        model = Order
        exclude = []  # Use exclude instead of fields='__all__' to avoid loading issues
        widgets = {
            'check_in_date': forms.DateInput(attrs={'type': 'date'}),
            'check_out_date': forms.DateInput(attrs={'type': 'date'}),
            'departure_date': forms.DateInput(attrs={'type': 'date'}),
            'notes': forms.Textarea(attrs={'rows': 3, 'cols': 50}),
        }
    
    def clean_total_amount(self):
        """Validate total amount"""
        total = self.cleaned_data.get('total_amount')
        if total is not None and total < 0:
            raise forms.ValidationError("Total amount cannot be negative")
        return total
    
    def clean(self):
        """Validate order data"""
        cleaned_data = super().clean()
        check_in = cleaned_data.get('check_in_date')
        check_out = cleaned_data.get('check_out_date')
        
        if check_in and check_out and check_in >= check_out:
            raise forms.ValidationError("Check-in date must be before check-out date.")
        
        return cleaned_data


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    form = OrderAdminForm
    list_display = [
        'order_number', 'user', 'customer_type', 'status', 'payment_status', 'total_amount', 
        'total_items', 'has_hotel_bookings', 'has_flight_bookings', 'created_at'
    ]
    list_filter = [
        'status', 'payment_status', 'customer_type', 'created_at', 'check_in_date', 'departure_date'
    ]
    search_fields = [
        'order_number', 'user__email', 'customer_name', 'customer_email'
    ]
    readonly_fields = [
        'order_number', 'created_at', 'updated_at', 'total_items', 
        'has_hotel_bookings', 'has_flight_bookings'
    ]
    inlines = [OrderHotelItemInline, OrderFlightItemInline]
    date_hierarchy = 'created_at'
    ordering = ['-created_at']
    actions = ['mark_as_confirmed', 'mark_as_paid', 'mark_as_cancelled', 'recalculate_totals']
    
    fieldsets = (
        ('Order Information', {
            'fields': ('order_number', 'user', 'customer_type', 'status', 'payment_status')
        }),
        ('Pricing', {
            'fields': ('subtotal', 'tax_amount', 'service_fee', 'total_amount'),
            'classes': ('collapse',)
        }),
        ('Travel Dates', {
            'fields': ('check_in_date', 'check_out_date', 'departure_date'),
            'classes': ('collapse',)
        }),
        ('Customer Information', {
            'fields': ('customer_name', 'customer_email', 'customer_phone')
        }),
        ('Additional Information', {
            'fields': ('notes', 'metadata'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def total_items(self, obj):
        """Display total number of items"""
        return obj.total_items
    total_items.short_description = 'Total Items'
    
    def has_hotel_bookings(self, obj):
        """Display if order has hotel bookings"""
        if obj.has_hotel_bookings:
            return format_html('<span style="color: green;">✓ Hotels</span>')
        return format_html('<span style="color: gray;">-</span>')
    has_hotel_bookings.short_description = 'Hotels'
    
    def has_flight_bookings(self, obj):
        """Display if order has flight bookings"""
        if obj.has_flight_bookings:
            return format_html('<span style="color: blue;">✓ Flights</span>')
        return format_html('<span style="color: gray;">-</span>')
    has_flight_bookings.short_description = 'Flights'
    
    def mark_as_confirmed(self, request, queryset):
        """Mark selected orders as confirmed"""
        queryset.update(status='CONFIRMED')
        self.message_user(request, f"{queryset.count()} orders marked as confirmed.")
    mark_as_confirmed.short_description = "Mark as confirmed"
    
    def mark_as_paid(self, request, queryset):
        """Mark selected orders as paid"""
        queryset.update(status='PAID', payment_status='PAID')
        self.message_user(request, f"{queryset.count()} orders marked as paid.")
    mark_as_paid.short_description = "Mark as paid"
    
    def mark_as_cancelled(self, request, queryset):
        """Mark selected orders as cancelled"""
        queryset.update(status='CANCELLED')
        self.message_user(request, f"{queryset.count()} orders marked as cancelled.")
    mark_as_cancelled.short_description = "Mark as cancelled"
    
    def recalculate_totals(self, request, queryset):
        """Recalculate totals for selected orders"""
        for order in queryset:
            order.calculate_totals()
            order.save()
        self.message_user(request, f"Totals recalculated for {queryset.count()} orders.")
    recalculate_totals.short_description = "Recalculate totals"
    
    def save_model(self, request, obj, form, change):
        """Override save to handle new orders properly"""
        if not change:
            # For new orders, save with default total first
            from decimal import Decimal
            obj.total_amount = Decimal('0.00')
        super().save_model(request, obj, form, change)
    
    def save_related(self, request, form, formsets, change):
        """Override to recalculate totals after saving related objects (items)"""
        super().save_related(request, form, formsets, change)
        # Recalculate totals after items are saved
        if form.instance.pk:
            form.instance.calculate_totals()
            form.instance.save()


# =============================================================================
# ORDER HOTEL ITEM ADMIN
# =============================================================================

class OrderHotelItemAdminForm(forms.ModelForm):
    """Custom form for OrderHotelItem with Jalali date pickers"""
    
    class Meta:
        model = OrderHotelItem
        fields = '__all__'
        widgets = {
            'check_in_date': forms.DateInput(attrs={'type': 'date'}),
            'check_out_date': forms.DateInput(attrs={'type': 'date'}),
            'special_requests': forms.Textarea(attrs={'rows': 3, 'cols': 50}),
        }
    
    def clean_total_price(self):
        """Validate total price"""
        total = self.cleaned_data.get('total_price')
        if total is not None and total < 0:
            raise forms.ValidationError("Total price cannot be negative")
        return total


@admin.register(OrderHotelItem)
class OrderHotelItemAdmin(admin.ModelAdmin):
    form = OrderHotelItemAdminForm
    list_display = [
        'id', 'order_number_link', 'hotel_name', 'provider_name', 'check_in_date', 
        'check_out_date', 'rooms_count', 'nights_count', 'total_price'
    ]
    list_display_links = ['id', 'hotel_name']  # Make these fields link to OrderHotelItem detail page
    list_filter = [
        'order__status', 'tour_hotel_option__hotel__city', 
        'check_in_date', 'check_out_date'
    ]
    search_fields = [
        'id', 'order__order_number', 'tour_hotel_option__hotel__name', 
        'tour_hotel_option__stop__package__agency__name'
    ]
    readonly_fields = ['nights_count', 'total_price']
    date_hierarchy = 'check_in_date'
    ordering = ['-created_at']
    
    inlines = [OrderHotelRoomTypeInline]
    fieldsets = (
        ('Order & Tour', {
            'fields': ('order', 'tour_hotel_option')
        }),
        ('Booking Details', {
            'fields': ('check_in_date', 'check_out_date', 'rooms_count', 'guests_count')
        }),
        ('Pricing', {
            'fields': ('nights_count', 'total_price')
        }),
        ('Guest Information', {
            'fields': ('guest_names', 'special_requests'),
            'classes': ('collapse',)
        }),
    )
    
    def order_number_link(self, obj):
        """Display order number with link to Order"""
        url = reverse('admin:order_order_change', args=[obj.order.id])
        return format_html('<a href="{}" target="_blank">{}</a>', url, obj.order.order_number)
    order_number_link.short_description = 'Order'
    
    def hotel_name(self, obj):
        """Display hotel name"""
        if obj.tour_hotel_option and obj.tour_hotel_option.hotel:
            return obj.tour_hotel_option.hotel.name
        return '-'
    hotel_name.short_description = 'Hotel'
    
    def provider_name(self, obj):
        """Display provider/agency name"""
        if obj.tour_hotel_option and obj.tour_hotel_option.stop and obj.tour_hotel_option.stop.package:
            return obj.tour_hotel_option.stop.package.agency.name
        return '-'
    provider_name.short_description = 'Agency'


# =============================================================================
# ORDER FLIGHT ITEM ADMIN
# =============================================================================

class OrderFlightItemAdminForm(forms.ModelForm):
    """Custom form for OrderFlightItem with Jalali date pickers"""
    
    class Meta:
        model = OrderFlightItem
        fields = '__all__'
        widgets = {
            'departure_date': forms.DateInput(attrs={'type': 'date'}),
            'special_requests': forms.Textarea(attrs={'rows': 3, 'cols': 50}),
        }
    
    def clean_total_price(self):
        """Validate total price"""
        total = self.cleaned_data.get('total_price')
        if total is not None and total < 0:
            raise forms.ValidationError("Total price cannot be negative")
        return total


@admin.register(OrderFlightItem)
class OrderFlightItemAdmin(admin.ModelAdmin):
    form = OrderFlightItemAdminForm
    list_display = [
        'order_number', 'flight_info', 'route', 'provider_name', 
        'departure_date', 'passengers_count', 'total_price'
    ]
    list_filter = [
        'order__status', 'departure_date', 'tour_flight_option__package__agency'
    ]
    search_fields = [
        'order__order_number', 'tour_flight_option__package__title', 'tour_flight_option__package__agency__name'
    ]
    readonly_fields = ['total_price']
    date_hierarchy = 'departure_date'
    ordering = ['-created_at']
    
    fieldsets = (
        ('Order & Tour', {
            'fields': ('order', 'tour_flight_option')
        }),
        ('Booking Details', {
            'fields': ('departure_date', 'passengers_count')
        }),
        ('Pricing', {
            'fields': ('unit_price', 'total_price')
        }),
        ('Passenger Information', {
            'fields': ('passenger_names', 'seat_preferences', 'special_requests'),
            'classes': ('collapse',)
        }),
    )
    
    def order_number(self, obj):
        """Display order number with link"""
        url = reverse('admin:order_order_change', args=[obj.order.id])
        return format_html('<a href="{}">{}</a>', url, obj.order.order_number)
    order_number.short_description = 'Order'
    
    def flight_info(self, obj):
        """Display flight information (first route if multiple)"""
        if obj.tour_flight_option:
            routes = obj.tour_flight_option.routes.all()
            if routes.exists():
                route = routes.first()
                code = route.company.code if route.company and route.company.code else ''
                num = route.route_number or ''
                count = routes.count()
                if count > 1:
                    return f"{code}{num} (+{count-1} more)"
                return f"{code}{num}"
        return '-'
    flight_info.short_description = 'Flight'
    
    def route(self, obj):
        """Display flight route (first route if multiple)"""
        if obj.tour_flight_option:
            routes = obj.tour_flight_option.routes.all()
            if routes.exists():
                route = routes.first()
                return f"{route.origin.name} → {route.destination.name}"
        return '-'
    route.short_description = 'Route'
    
    def provider_name(self, obj):
        """Display provider/agency name"""
        if obj.tour_flight_option and obj.tour_flight_option.package:
            return obj.tour_flight_option.package.agency.name
        return '-'
    provider_name.short_description = 'Agency'