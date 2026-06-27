from django.contrib import admin
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.contrib import messages
from django.utils.html import format_html
from django import forms
from django.db import models
import logging
import json
from datetime import timedelta
from .models import (
    Provider,
    ProviderHotelOffering,
    ProviderFlightOffering,
)

logger = logging.getLogger(__name__)

# =============================================================================
# PROVIDER ADMIN
# =============================================================================

class ProviderAdminForm(forms.ModelForm):
    """Custom form for Provider with validation"""
    
    class Meta:
        model = Provider
        fields = '__all__'
    
    def clean_stars(self):
        """Validate stars field"""
        stars = self.cleaned_data.get('stars')
        if stars is not None and (stars < 0 or stars > 5):
            raise forms.ValidationError("Stars must be between 0 and 5")
        return stars


class ProviderHotelOfferingInline(admin.TabularInline):
    """Inline for Provider's hotel offerings"""
    model = ProviderHotelOffering
    extra = 1
    fields = ['hotel', 'room_type', 'start_date', 'end_date', 'available_rooms', 'price_per_night', 'max_duration_nights', 'refundable', 'services', 'commission_rate', 'is_active']
    
    def get_formset(self, request, obj=None, **kwargs):
        formset = super().get_formset(request, obj, **kwargs)
        return formset


class ProviderFlightOfferingInline(admin.TabularInline):
    """Inline for Provider's flight offerings"""
    model = ProviderFlightOffering
    extra = 1
    fields = ['route', 'start_date', 'end_date', 'recurrence_type', 'available_seats', 'price_per_seat', 'is_active']
    
    def get_formset(self, request, obj=None, **kwargs):
        formset = super().get_formset(request, obj, **kwargs)
        return formset


@admin.register(Provider)
class ProviderAdmin(admin.ModelAdmin):
    form = ProviderAdminForm
    list_display = ['name', 'stars', 'is_active', 'total_hotels', 'created_at']
    list_filter = ['stars', 'is_active', 'created_at']
    search_fields = ['name', 'description', 'contact_email']
    inlines = [ProviderHotelOfferingInline, ProviderFlightOfferingInline]
    fields = ['name', 'description', 'stars', 'contact_email', 'contact_phone', 'website', 'is_active']
    
    def total_hotels(self, obj):
        """Count unique hotels this provider works with"""
        return obj.hotel_offerings.values('hotel').distinct().count()
    total_hotels.short_description = 'Total Hotels'


# =============================================================================
# PROVIDER HOTEL OFFERING ADMIN
# =============================================================================

class ProviderHotelOfferingAdminForm(forms.ModelForm):
    """Custom form for ProviderHotelOffering with validation and Jalali date pickers"""
    
    class Meta:
        model = ProviderHotelOffering
        fields = '__all__'
        widgets = {
            'services': forms.Textarea(attrs={'rows': 3, 'cols': 50}),
            'seo_keywords': forms.Textarea(attrs={'rows': 3, 'cols': 50}),
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Filter room types based on selected hotel
        if 'hotel' in self.data:
            try:
                hotel_id = int(self.data.get('hotel'))
                from accommodations.models import HotelRoomType
                # Get room types that belong to the selected hotel
                hotel_room_types = HotelRoomType.objects.filter(hotel_id=hotel_id)
                room_type_ids = hotel_room_types.values_list('room_type_id', flat=True)
                self.fields['room_type'].queryset = self.fields['room_type'].queryset.filter(id__in=room_type_ids)
            except (ValueError, TypeError):
                pass  # Invalid input from the client; ignore and fallback to empty queryset
        elif self.instance.pk:
            # If editing an existing instance, show the current room type
            self.fields['room_type'].queryset = self.fields['room_type'].queryset.filter(
                id=self.instance.room_type.id
            )
    
    def clean_services(self):
        """Validate services JSON field"""
        services = self.cleaned_data.get('services')
        if services:
            if isinstance(services, str):
                try:
                    services = json.loads(services)
                except json.JSONDecodeError as e:
                    raise forms.ValidationError(f"Invalid JSON format in services: {e}")
            
            if not isinstance(services, dict):
                raise forms.ValidationError("Services must be a valid JSON object (dictionary)")
        
        return services
    
    def clean_seo_keywords(self):
        """Validate SEO keywords JSON field"""
        keywords = self.cleaned_data.get('seo_keywords')
        if keywords:
            if isinstance(keywords, str):
                try:
                    keywords = json.loads(keywords)
                except json.JSONDecodeError as e:
                    raise forms.ValidationError(f"Invalid JSON format in SEO keywords: {e}")
            
            if not isinstance(keywords, list):
                raise forms.ValidationError("SEO keywords must be a valid JSON array (list)")
        
        return keywords
    
    def clean_available_rooms(self):
        """Validate available_rooms field"""
        available_rooms = self.cleaned_data.get('available_rooms')
        if available_rooms is not None and available_rooms <= 0:
            raise forms.ValidationError("Available rooms must be greater than 0")
        return available_rooms
    
    def clean_price_per_night(self):
        """Validate price_per_night field"""
        price = self.cleaned_data.get('price_per_night')
        if price is not None and price <= 0:
            raise forms.ValidationError("Price must be greater than 0")
        return price
    
    def clean_max_duration_nights(self):
        """Validate max_duration_nights field"""
        max_duration = self.cleaned_data.get('max_duration_nights')
        if max_duration is not None and max_duration <= 0:
            raise forms.ValidationError("Maximum duration nights must be greater than 0")
        return max_duration
    
    def clean(self):
        """Validate date range and duration constraints"""
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')
        max_duration = cleaned_data.get('max_duration_nights')
        
        if start_date and end_date and start_date > end_date:
            raise forms.ValidationError("Start date cannot be after end date.")
        
        # Validate that max_duration_nights doesn't exceed the offering period
        if (max_duration is not None and 
            start_date and end_date):
            offering_duration = (end_date - start_date).days + 1
            if max_duration > offering_duration:
                raise forms.ValidationError(
                    f"Maximum duration nights ({max_duration}) cannot exceed the offering period ({offering_duration} days)."
                )
        
        return cleaned_data


@admin.register(ProviderHotelOffering)
class ProviderHotelOfferingAdmin(admin.ModelAdmin):
    form = ProviderHotelOfferingAdminForm
    list_display = ['provider', 'hotel', 'room_type', 'date_range_display', 'available_rooms', 'price_per_night', 'max_duration_display', 'refundable_display', 'duration_days', 'total_price', 'commission_rate', 'is_active', 'created_at']
    list_filter = ['provider', 'hotel__city', 'hotel', 'room_type', 'refundable', 'start_date', 'is_active']
    search_fields = ['provider__name', 'hotel__name', 'room_type__name']
    date_hierarchy = 'start_date'
    ordering = ['provider', 'hotel', 'room_type', 'start_date']
    fieldsets = (
        ('Basic Information', {
            'fields': ('provider', 'hotel', 'room_type', 'start_date', 'end_date')
        }),
        ('Pricing & Availability', {
            'fields': ('available_rooms', 'price_per_night', 'max_duration_nights', 'refundable', 'currency')
        }),
        ('Services & Commission', {
            'fields': ('services', 'commission_rate', 'sponsored', 'is_active')
        }),
        ('SEO Fields', {
            'fields': ('seo_title', 'seo_description', 'seo_keywords'),
            'description': 'SEO fields for this specific hotel offering'
        }),
    )
    actions = ['set_zero_availability', 'reset_availability', 'initialize_availability']
    
    def date_range_display(self, obj):
        """Display date range in a readable format"""
        return f"{obj.start_date} to {obj.end_date}"
    date_range_display.short_description = 'Date Range'
    
    def max_duration_display(self, obj):
        """Display maximum duration in a user-friendly format"""
        return obj.max_duration_display
    max_duration_display.short_description = 'Max Duration'
    max_duration_display.admin_order_field = 'max_duration_nights'
    
    def refundable_display(self, obj):
        """Display refundable status with color coding"""
        if obj.refundable:
            return format_html('<span style="color: green;">✓ Yes</span>')
        else:
            return format_html('<span style="color: red;">✗ No</span>')
    refundable_display.short_description = 'Refundable'
    refundable_display.admin_order_field = 'refundable'
    
    def set_zero_availability(self, request, queryset):
        queryset.update(available_rooms=0)
        self.message_user(request, "Selected offerings set to zero availability.")
    set_zero_availability.short_description = "Mark as fully booked"
    
    def reset_availability(self, request, queryset):
        # This would need custom logic based on your business rules
        self.message_user(request, "Reset availability action - implement based on your business logic.")
    reset_availability.short_description = "Reset availability"
    
    def initialize_availability(self, request, queryset):
        """Initialize availability for selected providers"""
        days = 365
        start_date = timezone.now().date()
        end_date = start_date + timedelta(days=days)
        
        # This would need custom logic based on your business rules
        self.message_user(request, "Initialize availability action - implement based on your business logic.")
    initialize_availability.short_description = "Initialize availability for 1 year"


# =============================================================================
# PROVIDER FLIGHT OFFERING ADMIN
# =============================================================================

class ProviderFlightOfferingAdminForm(forms.ModelForm):
    """Custom form for ProviderFlightOffering with validation and Jalali date pickers"""
    
    # Custom fields for user-friendly day selection
    monday = forms.BooleanField(required=False, label='دوشنبه (Monday)')
    tuesday = forms.BooleanField(required=False, label='سه‌شنبه (Tuesday)')
    wednesday = forms.BooleanField(required=False, label='چهارشنبه (Wednesday)')
    thursday = forms.BooleanField(required=False, label='پنج‌شنبه (Thursday)')
    friday = forms.BooleanField(required=False, label='جمعه (Friday)')
    saturday = forms.BooleanField(required=False, label='شنبه (Saturday)')
    sunday = forms.BooleanField(required=False, label='یکشنبه (Sunday)')
    
    class Meta:
        model = ProviderFlightOffering
        fields = '__all__'
        widgets = {
            'services': forms.Textarea(attrs={'rows': 3, 'cols': 50}),
            'days_of_week': forms.HiddenInput(),  # Hide the raw JSON field
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Populate checkboxes from existing days_of_week
        if self.instance and self.instance.pk and self.instance.days_of_week:
            days = self.instance.days_of_week
            if 0 in days:
                self.fields['monday'].initial = True
            if 1 in days:
                self.fields['tuesday'].initial = True
            if 2 in days:
                self.fields['wednesday'].initial = True
            if 3 in days:
                self.fields['thursday'].initial = True
            if 4 in days:
                self.fields['friday'].initial = True
            if 5 in days:
                self.fields['saturday'].initial = True
            if 6 in days:
                self.fields['sunday'].initial = True
        
        # Add helpful hints with dark theme support
        self.fields['recurrence_type'].help_text = (
            '<div style="margin-top: 5px;">'
            '<strong style="color: var(--body-fg, #333);">Daily:</strong> Flight operates every day in the date range<br>'
            '<strong style="color: var(--body-fg, #333);">Weekly:</strong> Flight operates only on selected days below<br>'
            '<strong style="color: var(--body-fg, #333);">Custom:</strong> For future custom patterns'
            '</div>'
        )
    
    def clean_services(self):
        """Validate services JSON field"""
        services = self.cleaned_data.get('services')
        if services:
            if isinstance(services, str):
                try:
                    services = json.loads(services)
                except json.JSONDecodeError as e:
                    raise forms.ValidationError(f"Invalid JSON format in services: {e}")
            
            if not isinstance(services, dict):
                raise forms.ValidationError("Services must be a valid JSON object (dictionary)")
        
        return services or {}
    
    def clean_available_seats(self):
        """Validate available_seats field"""
        available_seats = self.cleaned_data.get('available_seats')
        if available_seats is not None and available_seats <= 0:
            raise forms.ValidationError("Available seats must be greater than 0")
        return available_seats
    
    def clean_price_per_seat(self):
        """Validate price_per_seat field"""
        price = self.cleaned_data.get('price_per_seat')
        if price is not None and price <= 0:
            raise forms.ValidationError("Price must be greater than 0")
        return price
    
    def clean(self):
        """Validate date range and recurrence settings, convert checkboxes to days_of_week"""
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')
        recurrence_type = cleaned_data.get('recurrence_type')
        
        if start_date and end_date and start_date > end_date:
            raise forms.ValidationError("Start date cannot be after end date.")
        
        # Convert checkbox selections to days_of_week list
        selected_days = []
        if cleaned_data.get('monday'):
            selected_days.append(0)
        if cleaned_data.get('tuesday'):
            selected_days.append(1)
        if cleaned_data.get('wednesday'):
            selected_days.append(2)
        if cleaned_data.get('thursday'):
            selected_days.append(3)
        if cleaned_data.get('friday'):
            selected_days.append(4)
        if cleaned_data.get('saturday'):
            selected_days.append(5)
        if cleaned_data.get('sunday'):
            selected_days.append(6)
        
        # Set days_of_week based on recurrence type
        if recurrence_type == 'WEEKLY':
            if not selected_days:
                raise forms.ValidationError("Please select at least one day of the week for weekly recurrence.")
            cleaned_data['days_of_week'] = selected_days
        elif recurrence_type == 'DAILY':
            # For daily, set empty list (all days)
            cleaned_data['days_of_week'] = []
        else:
            # For custom or other types
            cleaned_data['days_of_week'] = []
        
        return cleaned_data


@admin.register(ProviderFlightOffering)
class ProviderFlightOfferingAdmin(admin.ModelAdmin):
    form = ProviderFlightOfferingAdminForm
    list_display = ['provider', 'route_info', 'route_path', 'date_range_display', 'recurrence_display', 'operating_days', 'available_seats', 'price_per_seat', 'duration_days', 'commission_rate', 'is_active', 'created_at']
    list_filter = ['provider', 'route__company', 'recurrence_type', 'route__origin__country', 'start_date', 'is_active']
    search_fields = ['provider__name', 'route__route_number', 'route__company__name', 'route__company__code']
    date_hierarchy = 'start_date'
    ordering = ['provider', 'route', 'start_date']
    fieldsets = (
        ('Basic Information', {
            'fields': ('provider', 'route', 'start_date', 'end_date')
        }),
        ('Recurrence Pattern', {
            'fields': (
                'recurrence_type', 
                'days_of_week',
                ('monday', 'tuesday', 'wednesday', 'thursday'),
                ('friday', 'saturday', 'sunday')
            ),
            'description': (
                '<div style="'
                'background: var(--primary-bg, #e7f3ff); '
                'color: var(--body-fg, #333); '
                'padding: 15px; '
                'border-radius: 5px; '
                'margin-bottom: 10px; '
                'border: 1px solid var(--hairline-color, #e1e1e1);'
                '">'
                '<strong style="color: var(--body-fg, #333);">📅 How to Configure Route Schedule:</strong><br><br>'
                '<strong style="color: var(--body-fg, #333);">1. Daily (روزانه):</strong> Route operates every day from start date to end date.<br>'
                '   → No need to select days below<br><br>'
                '<strong style="color: var(--body-fg, #333);">2. Weekly (هفتگی):</strong> Route operates only on selected days.<br>'
                '   → Check the days below when this route operates<br>'
                '   → Example: Check Friday and Saturday for weekend flights<br><br>'
                '<strong style="color: var(--body-fg, #333);">3. Custom (سفارشی):</strong> For future custom patterns<br>'
                '</div>'
                '<style>'
                '@media (prefers-color-scheme: dark) {'
                '  .module .fieldset-recurrence-pattern .description div {'
                '    background: var(--darkened-bg, #2d2d2d) !important;'
                '    color: var(--body-fg, #f8f8f8) !important;'
                '    border-color: var(--hairline-color, #444) !important;'
                '  }'
                '  .module .fieldset-recurrence-pattern .description strong {'
                '    color: var(--body-fg, #f8f8f8) !important;'
                '  }'
                '}'
                '[data-theme="dark"] .module .fieldset-recurrence-pattern .description div {'
                '  background: var(--darkened-bg, #2d2d2d) !important;'
                '  color: var(--body-fg, #f8f8f8) !important;'
                '  border-color: var(--hairline-color, #444) !important;'
                '}'
                '[data-theme="dark"] .module .fieldset-recurrence-pattern .description strong {'
                '  color: var(--body-fg, #f8f8f8) !important;'
                '}'
                '</style>'
            ),
            'classes': ['fieldset-recurrence-pattern']
        }),
        ('Pricing & Availability', {
            'fields': ('available_seats', 'price_per_seat'),
            'description': 'Set the number of available seats and price per seat for this offering'
        }),
        ('Services & Commission', {
            'fields': ('services', 'commission_rate', 'is_active'),
            'description': 'Additional services (JSON format) and commission rate'
        }),
    )
    actions = ['set_zero_availability', 'reset_availability', 'initialize_availability']
    
    def route_info(self, obj):
        if obj.route and obj.route.company:
            code = obj.route.company.code or ''
            num = obj.route.route_number or ''
            return f"{code}{num}"
        return "-"
    route_info.short_description = 'Route'
    route_info.admin_order_field = 'route__route_number'
    
    def route_path(self, obj):
        if obj.route and obj.route.origin and obj.route.destination:
            return f"{obj.route.origin.name} → {obj.route.destination.name}"
        return "-"
    route_path.short_description = 'Path'
    
    def date_range_display(self, obj):
        """Display date range in a readable format"""
        return f"{obj.start_date} to {obj.end_date}"
    date_range_display.short_description = 'Date Range'
    
    def recurrence_display(self, obj):
        """Display recurrence pattern"""
        return obj.recurrence_display
    recurrence_display.short_description = 'Operates'
    
    def operating_days(self, obj):
        """Display number of operating days"""
        return f"{obj.operating_days_count} days"
    operating_days.short_description = 'Operating Days'
    
    def set_zero_availability(self, request, queryset):
        queryset.update(available_seats=0)
        self.message_user(request, "Selected offerings set to zero availability.")
    set_zero_availability.short_description = "Mark as fully booked"
    
    def reset_availability(self, request, queryset):
        # This would need custom logic based on your business rules
        self.message_user(request, "Reset availability action - implement based on your business logic.")
    reset_availability.short_description = "Reset availability"
    
    def initialize_availability(self, request, queryset):
        """Initialize availability for selected providers"""
        days = 365
        start_date = timezone.now().date()
        end_date = start_date + timedelta(days=days)
        
        # This would need custom logic based on your business rules
        self.message_user(request, "Initialize availability action - implement based on your business logic.")
    initialize_availability.short_description = "Initialize availability for 1 year"