"""
Django Admin for Tour App - Session Tracking
"""
from django.contrib import admin
from django.contrib.sessions.models import Session
from django.utils.html import format_html
from django.utils import timezone
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from datetime import timedelta
import json

from .models import (
    Agency,
    AgencyService,
    TourPackage,
    TourPackageAgencyService,
    TourPackageStop,
    Departure,
    FlightOption,
    HotelOption,
    HotelOptionRoomType,
    PriceMatrix,
)

from tour.utils.booking_session import (
    SESSION_KEY_BOOKING_DATA,
    SESSION_KEY_SEARCH_PARAMS,
    SESSION_KEY_ROOM_SELECTION,
    SESSION_KEY_FLIGHT_SELECTION,
    SESSION_KEY_PASSENGER_INFO,
    SESSION_KEY_BOOKING_STEP,
    SESSION_KEY_PASSENGER_PAGE_ENTERED,
    BOOKING_STEP_SEARCH,
    BOOKING_STEP_ROOM_SELECTED,
    BOOKING_STEP_FLIGHT_SELECTED,
    BOOKING_STEP_PASSENGER_INFO,
    BOOKING_STEP_COMPLETE,
    PASSENGER_PAGE_TIME_LIMIT,
)


def decode_session_data(session_data):
    """Decode Django session data"""
    from django.contrib.sessions.backends.db import SessionStore
    try:
        store = SessionStore()
        return store.decode(session_data)
    except Exception:
        return {}


def get_booking_data_from_session(session):
    """Extract booking data from session"""
    decoded = decode_session_data(session.session_data)
    
    booking_data = {
        'session_key': session.session_key,
        'expire_date': session.expire_date,
        'is_expired': session.expire_date < timezone.now(),
        'search_params': decoded.get(SESSION_KEY_SEARCH_PARAMS),
        'room_selection': decoded.get(SESSION_KEY_ROOM_SELECTION),
        'flight_selection': decoded.get(SESSION_KEY_FLIGHT_SELECTION),
        'passenger_info': decoded.get(SESSION_KEY_PASSENGER_INFO),
        'booking_step': decoded.get(SESSION_KEY_BOOKING_STEP, BOOKING_STEP_SEARCH),
        'passenger_page_entered': decoded.get(SESSION_KEY_PASSENGER_PAGE_ENTERED),
        'booking_data': decoded.get(SESSION_KEY_BOOKING_DATA),
    }
    
    # Check if passenger page expired
    if booking_data['passenger_page_entered']:
        try:
            entered_time = timezone.datetime.fromisoformat(
                booking_data['passenger_page_entered'].replace('Z', '+00:00')
            )
            # Ensure entered_time is aware (timezone.now() returns aware datetime)
            if not timezone.is_aware(entered_time):
                entered_time = timezone.make_aware(entered_time)
            elapsed = (timezone.now() - entered_time).total_seconds()
            booking_data['passenger_page_expired'] = elapsed > PASSENGER_PAGE_TIME_LIMIT
            booking_data['remaining_time'] = max(0, int(PASSENGER_PAGE_TIME_LIMIT - elapsed))
        except (ValueError, AttributeError):
            booking_data['passenger_page_expired'] = False
            booking_data['remaining_time'] = None
    else:
        booking_data['passenger_page_expired'] = False
        booking_data['remaining_time'] = None
    
    return booking_data


# Custom filters for admin (must be defined before admin class)
class BookingStepFilter(admin.SimpleListFilter):
    title = 'Booking Step'
    parameter_name = 'booking_step'
    
    def lookups(self, request, model_admin):
        return [
            (BOOKING_STEP_SEARCH, 'Search'),
            (BOOKING_STEP_ROOM_SELECTED, 'Room Selected'),
            (BOOKING_STEP_FLIGHT_SELECTED, 'Flight Selected'),
            (BOOKING_STEP_PASSENGER_INFO, 'Passenger Info'),
        ]
    
    def queryset(self, request, queryset):
        if not self.value():
            return queryset
        
        # Filter sessions by booking step
        filtered = []
        for session in queryset:
            booking_data = get_booking_data_from_session(session)
            if booking_data.get('booking_step') == self.value():
                filtered.append(session.session_key)
        
        return queryset.filter(session_key__in=filtered)


class HasRoomSelectionFilter(admin.SimpleListFilter):
    title = 'Has Room Selection'
    parameter_name = 'has_room'
    
    def lookups(self, request, model_admin):
        return [
            ('yes', 'Yes'),
            ('no', 'No'),
        ]
    
    def queryset(self, request, queryset):
        if not self.value():
            return queryset
        
        filtered = []
        for session in queryset:
            booking_data = get_booking_data_from_session(session)
            has_room = bool(booking_data.get('room_selection'))
            
            if self.value() == 'yes' and has_room:
                filtered.append(session.session_key)
            elif self.value() == 'no' and not has_room:
                filtered.append(session.session_key)
        
        return queryset.filter(session_key__in=filtered)


class HasFlightSelectionFilter(admin.SimpleListFilter):
    title = 'Has Flight Selection'
    parameter_name = 'has_flight'
    
    def lookups(self, request, model_admin):
        return [
            ('yes', 'Yes'),
            ('no', 'No'),
        ]
    
    def queryset(self, request, queryset):
        if not self.value():
            return queryset
        
        filtered = []
        for session in queryset:
            booking_data = get_booking_data_from_session(session)
            has_flight = bool(booking_data.get('flight_selection'))
            
            if self.value() == 'yes' and has_flight:
                filtered.append(session.session_key)
            elif self.value() == 'no' and not has_flight:
                filtered.append(session.session_key)
        
        return queryset.filter(session_key__in=filtered)


class HasPassengerInfoFilter(admin.SimpleListFilter):
    title = 'Has Passenger Info'
    parameter_name = 'has_passenger'
    
    def lookups(self, request, model_admin):
        return [
            ('yes', 'Yes'),
            ('no', 'No'),
        ]
    
    def queryset(self, request, queryset):
        if not self.value():
            return queryset
        
        filtered = []
        for session in queryset:
            booking_data = get_booking_data_from_session(session)
            has_passenger = bool(booking_data.get('passenger_info'))
            
            if self.value() == 'yes' and has_passenger:
                filtered.append(session.session_key)
            elif self.value() == 'no' and not has_passenger:
                filtered.append(session.session_key)
        
        return queryset.filter(session_key__in=filtered)


# Tour App Model Admins
@admin.register(Agency)
class AgencyAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'created_at']
    search_fields = ['name', 'slug']
    prepopulated_fields = {'slug': ('name',)}
    ordering = ['name']


@admin.register(AgencyService)
class AgencyServiceAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'created_at']
    search_fields = ['name', 'slug']
    prepopulated_fields = {'slug': ('name',)}
    ordering = ['name']


class TourPackageStopInline(admin.TabularInline):
    model = TourPackageStop
    extra = 1
    ordering = ['stop_order']


class TourPackageAgencyServiceInline(admin.TabularInline):
    model = TourPackageAgencyService
    extra = 1
    autocomplete_fields = ['agency_service']


@admin.register(TourPackage)
class TourPackageAdmin(admin.ModelAdmin):
    list_display = ['title', 'agency', 'total_nights', 'slug', 'created_at']
    list_filter = ['agency', 'created_at']
    search_fields = ['title', 'slug', 'agency__name']
    prepopulated_fields = {'slug': ('title',)}
    filter_horizontal = ['origin']
    inlines = [TourPackageStopInline, TourPackageAgencyServiceInline]
    ordering = ['-created_at']
    fieldsets = (
        ('Basic Information', {
            'fields': ('agency', 'title', 'slug', 'total_nights')
        }),
        ('Locations', {
            'fields': ('origin',)
        }),
        ('Details', {
            'fields': ('required_documents', 'cancelation_policy', 'extra_information')
        }),
    )


@admin.register(TourPackageAgencyService)
class TourPackageAgencyServiceAdmin(admin.ModelAdmin):
    list_display = ['tour_package', 'agency_service', 'show_in_hotel_search_api', 'created_at']
    list_filter = ['show_in_hotel_search_api', 'created_at']
    search_fields = ['tour_package__title', 'agency_service__name']
    autocomplete_fields = ['tour_package', 'agency_service']


@admin.register(TourPackageStop)
class TourPackageStopAdmin(admin.ModelAdmin):
    list_display = ['package', 'destination', 'stop_order', 'nights', 'created_at']
    list_filter = ['package', 'destination', 'created_at']
    search_fields = ['package__title', 'destination__name']
    ordering = ['package', 'stop_order']


class FlightOptionInline(admin.TabularInline):
    model = FlightOption
    extra = 0
    filter_horizontal = ['routes']


@admin.register(FlightOption)
class FlightOptionAdmin(admin.ModelAdmin):
    list_display = ['package', 'route_count', 'departures_display', 'created_at']
    list_filter = ['package', 'created_at']
    search_fields = ['package__title']
    filter_horizontal = ['routes']
    ordering = ['-created_at']
    
    def get_queryset(self, request):
        """Optimize queryset by prefetching departures and selecting related package"""
        qs = super().get_queryset(request)
        return qs.select_related('package').prefetch_related('departures', 'routes')
    
    def route_count(self, obj):
        return obj.routes.count()
    route_count.short_description = 'Routes'
    
    def departures_display(self, obj):
        """Display departures for this flight option"""
        try:
            # Get departures - prefetch_related makes this use cached data
            departures_qs = obj.departures.all()
            
            # Convert to list to work with prefetched data efficiently
            departures_list = list(departures_qs)
            count = len(departures_list)
            
            if count == 0:
                return '-'
            
            # Get first 3 departure dates
            first_departures = departures_list[:3]
            dates = [dep.departure_date_jalali for dep in first_departures if dep.departure_date_jalali]
            
            if not dates:
                return f'{count} departure(s)'
            
            result = ', '.join(dates)
            if count > 3:
                result += f' (+{count - 3} more)'
            
            return result
        except (AttributeError, Exception):
            return '-'
    departures_display.short_description = 'Departures'


class DepartureInline(admin.TabularInline):
    model = Departure
    extra = 0
    fields = ['departure_date_jalali', 'return_date_jalali', 'month', 'seats_total', 'seats_booked']


@admin.register(Departure)
class DepartureAdmin(admin.ModelAdmin):
    list_display = ['flight_option', 'departure_date_jalali', 'return_date_jalali', 'month', 'seats_total', 'seats_booked', 'seats_available_display', 'created_at']
    list_filter = ['month', 'created_at']
    search_fields = ['flight_option__package__title', 'departure_date_jalali', 'return_date_jalali']
    ordering = ['departure_date_jalali']
    
    def seats_available_display(self, obj):
        return obj.seats_available
    seats_available_display.short_description = 'Available Seats'


class HotelOptionRoomTypeInline(admin.TabularInline):
    model = HotelOptionRoomType
    extra = 1
    autocomplete_fields = ['room_type']


@admin.register(HotelOption)
class HotelOptionAdmin(admin.ModelAdmin):
    list_display = ['hotel', 'stop', 'meal_service', 'room_type_count', 'child_with_bed_irr', 'child_without_bed_irr', 'infant_irr', 'created_at']
    list_filter = ['meal_service', 'created_at']
    search_fields = ['hotel__name', 'stop__package__title']
    autocomplete_fields = ['hotel', 'stop']
    inlines = [HotelOptionRoomTypeInline]
    ordering = ['hotel__name']
    
    def room_type_count(self, obj):
        return obj.room_types.count()
    room_type_count.short_description = 'Room Types'


@admin.register(HotelOptionRoomType)
class HotelOptionRoomTypeAdmin(admin.ModelAdmin):
    list_display = ['hotel_option', 'room_type', 'base_price_irr', 'created_at']
    list_filter = ['created_at']
    search_fields = ['hotel_option__hotel__name', 'room_type__name']
    autocomplete_fields = ['hotel_option', 'room_type']


@admin.register(PriceMatrix)
class PriceMatrixAdmin(admin.ModelAdmin):
    list_display = ['departure', 'combo_key_display', 'total_price_irr', 'created_at']
    list_filter = ['created_at']
    search_fields = ['departure__flight_option__package__title']
    ordering = ['-created_at']
    
    def combo_key_display(self, obj):
        return format_html('<pre>{}</pre>', json.dumps(obj.combo_key, indent=2, ensure_ascii=False))
    combo_key_display.short_description = 'Combo Key'


@admin.register(Session)
class BookingSessionAdmin(admin.ModelAdmin):
    """
    Custom admin for Django Session model to visualize booking sessions
    """
    list_display = [
        'session_key_short',
        'booking_step_badge',
        'search_info',
        'has_room_selection',
        'has_flight_selection',
        'has_passenger_info',
        'passenger_timer_status',
        'expire_date',
        'is_expired',
    ]
    list_filter = [
        'expire_date',
        BookingStepFilter,
        HasRoomSelectionFilter,
        HasFlightSelectionFilter,
        HasPassengerInfoFilter,
    ]
    search_fields = ['session_key']
    readonly_fields = [
        'session_key',
        'expire_date',
        'is_expired_display',
        'decoded_session_data',
        'booking_summary',
        'booking_step_display',
        'search_params_display',
        'room_selection_display',
        'flight_selection_display',
        'passenger_info_display',
        'passenger_timer_display',
    ]
    fieldsets = (
        ('Session Info', {
            'fields': ('session_key', 'expire_date', 'is_expired_display')
        }),
        ('Booking Summary', {
            'fields': ('booking_summary', 'booking_step_display')
        }),
        ('Search Parameters', {
            'fields': ('search_params_display',),
            'classes': ('collapse',)
        }),
        ('Room Selection', {
            'fields': ('room_selection_display',),
            'classes': ('collapse',)
        }),
        ('Flight Selection', {
            'fields': ('flight_selection_display',),
            'classes': ('collapse',)
        }),
        ('Passenger Info', {
            'fields': ('passenger_info_display', 'passenger_timer_display'),
            'classes': ('collapse',)
        }),
        ('Raw Session Data', {
            'fields': ('decoded_session_data',),
            'classes': ('collapse',)
        }),
    )
    
    def get_current_session_key(self, request):
        """Get the current user's session key"""
        return getattr(request.session, 'session_key', None)
    
    def delete_model(self, request, obj):
        """Prevent deleting the current user's session"""
        current_session_key = self.get_current_session_key(request)
        if current_session_key and obj.session_key == current_session_key:
            raise PermissionDenied("You cannot delete your own session. Please log out instead.")
        super().delete_model(request, obj)
    
    def delete_queryset(self, request, queryset):
        """Prevent deleting the current user's session from queryset"""
        current_session_key = self.get_current_session_key(request)
        if current_session_key:
            # Filter out the current session
            safe_queryset = queryset.exclude(session_key=current_session_key)
            deleted_count = queryset.count() - safe_queryset.count()
            
            if deleted_count > 0:
                messages.warning(
                    request,
                    f"{deleted_count} session(s) were skipped because they belong to the current user."
                )
        else:
            safe_queryset = queryset
        
        super().delete_queryset(request, safe_queryset)
    
    def session_key_short(self, obj):
        """Display shortened session key"""
        return obj.session_key[:12] + '...' if len(obj.session_key) > 12 else obj.session_key
    session_key_short.short_description = 'Session Key'
    
    def get_booking_data(self, obj):
        """Get booking data for this session"""
        return get_booking_data_from_session(obj)
    
    def booking_step_badge(self, obj):
        """Display booking step with color badge"""
        booking_data = self.get_booking_data(obj)
        step = booking_data.get('booking_step', BOOKING_STEP_SEARCH)
        
        step_colors = {
            BOOKING_STEP_SEARCH: 'gray',
            BOOKING_STEP_ROOM_SELECTED: 'blue',
            BOOKING_STEP_FLIGHT_SELECTED: 'orange',
            BOOKING_STEP_PASSENGER_INFO: 'green',
            BOOKING_STEP_COMPLETE: 'purple',
        }
        
        step_labels = {
            BOOKING_STEP_SEARCH: 'Search',
            BOOKING_STEP_ROOM_SELECTED: 'Room Selected',
            BOOKING_STEP_FLIGHT_SELECTED: 'Flight Selected',
            BOOKING_STEP_PASSENGER_INFO: 'Passenger Info',
            BOOKING_STEP_COMPLETE: 'Complete',
        }
        
        color = step_colors.get(step, 'gray')
        label = step_labels.get(step, step)
        
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 8px; border-radius: 3px; font-size: 11px;">{}</span>',
            color,
            label
        )
    booking_step_badge.short_description = 'Step'
    
    def search_info(self, obj):
        """Display search parameters"""
        booking_data = self.get_booking_data(obj)
        search_params = booking_data.get('search_params', {})
        
        if not search_params:
            return '-'
        
        origin = search_params.get('origin', 'N/A')
        destination = search_params.get('destination', 'N/A')
        return f"{origin} → {destination}"
    search_info.short_description = 'Search'
    
    def has_room_selection(self, obj):
        """Check if room is selected"""
        booking_data = self.get_booking_data(obj)
        return '✓' if booking_data.get('room_selection') else '✗'
    has_room_selection.short_description = 'Room'
    
    def has_flight_selection(self, obj):
        """Check if flight is selected"""
        booking_data = self.get_booking_data(obj)
        return '✓' if booking_data.get('flight_selection') else '✗'
    has_flight_selection.short_description = 'Flight'
    
    def has_passenger_info(self, obj):
        """Check if passenger info exists"""
        booking_data = self.get_booking_data(obj)
        return '✓' if booking_data.get('passenger_info') else '✗'
    has_passenger_info.short_description = 'Passenger'
    
    def passenger_timer_status(self, obj):
        """Display passenger page timer status"""
        booking_data = self.get_booking_data(obj)
        
        if not booking_data.get('passenger_page_entered'):
            return '-'
        
        if booking_data.get('passenger_page_expired'):
            return format_html('<span style="color: red;">Expired</span>')
        
        remaining = booking_data.get('remaining_time')
        if remaining is not None:
            mins = remaining // 60
            secs = remaining % 60
            return f"{mins}:{secs:02d}"
        
        return '-'
    passenger_timer_status.short_description = 'Timer'
    
    def is_expired(self, obj):
        """Check if session is expired"""
        return obj.expire_date < timezone.now()
    is_expired.boolean = True
    is_expired.short_description = 'Expired'
    
    def decoded_session_data(self, obj):
        """Display decoded session data"""
        decoded = decode_session_data(obj.session_data)
        return format_html('<pre>{}</pre>', json.dumps(decoded, indent=2, ensure_ascii=False))
    decoded_session_data.short_description = 'Decoded Session Data'
    
    def booking_summary(self, obj):
        """Display booking summary"""
        booking_data = self.get_booking_data(obj)
        
        summary = []
        summary.append(f"<strong>Step:</strong> {booking_data.get('booking_step', 'N/A')}")
        
        search_params = booking_data.get('search_params', {})
        if search_params:
            summary.append(f"<strong>Origin:</strong> {search_params.get('origin', 'N/A')}")
            summary.append(f"<strong>Destination:</strong> {search_params.get('destination', 'N/A')}")
        
        room_selection = booking_data.get('room_selection')
        if room_selection:
            summary.append(f"<strong>Hotel:</strong> {room_selection.get('hotel_name', 'N/A')}")
            summary.append(f"<strong>Total Price:</strong> {room_selection.get('total_price', 'N/A')} تومان")
        
        flight_selection = booking_data.get('flight_selection')
        if flight_selection:
            flight_count = len(flight_selection.get('flight_option_ids', []))
            summary.append(f"<strong>Flights Selected:</strong> {flight_count}")
        
        passenger_info = booking_data.get('passenger_info')
        if passenger_info:
            passenger_count = len(passenger_info.get('passengers', []))
            summary.append(f"<strong>Passengers:</strong> {passenger_count}")
        
        return format_html('<br>'.join(summary))
    booking_summary.short_description = 'Summary'
    
    def booking_step_display(self, obj):
        """Display booking step"""
        booking_data = self.get_booking_data(obj)
        step = booking_data.get('booking_step', BOOKING_STEP_SEARCH)
        return self.booking_step_badge(obj)
    booking_step_display.short_description = 'Current Step'
    
    def is_expired_display(self, obj):
        """Display expiration status"""
        is_expired = obj.expire_date < timezone.now()
        if is_expired:
            return format_html('<span style="color: red;">Expired</span>')
        else:
            time_left = obj.expire_date - timezone.now()
            return f"Expires in {time_left}"
    is_expired_display.short_description = 'Status'
    
    def search_params_display(self, obj):
        """Display search parameters"""
        booking_data = self.get_booking_data(obj)
        search_params = booking_data.get('search_params', {})
        
        if not search_params:
            return 'No search parameters'
        
        return format_html('<pre>{}</pre>', json.dumps(search_params, indent=2, ensure_ascii=False))
    search_params_display.short_description = 'Search Parameters'
    
    def room_selection_display(self, obj):
        """Display room selection"""
        booking_data = self.get_booking_data(obj)
        room_selection = booking_data.get('room_selection')
        
        if not room_selection:
            return 'No room selected'
        
        return format_html('<pre>{}</pre>', json.dumps(room_selection, indent=2, ensure_ascii=False))
    room_selection_display.short_description = 'Room Selection'
    
    def flight_selection_display(self, obj):
        """Display flight selection"""
        booking_data = self.get_booking_data(obj)
        flight_selection = booking_data.get('flight_selection')
        
        if not flight_selection:
            return 'No flights selected'
        
        return format_html('<pre>{}</pre>', json.dumps(flight_selection, indent=2, ensure_ascii=False))
    flight_selection_display.short_description = 'Flight Selection'
    
    def passenger_info_display(self, obj):
        """Display passenger info (masked for privacy)"""
        booking_data = self.get_booking_data(obj)
        passenger_info = booking_data.get('passenger_info')
        
        if not passenger_info:
            return 'No passenger information'
        
        # Mask sensitive data for display
        masked_info = passenger_info.copy()
        if 'passengers' in masked_info:
            masked_passengers = []
            for p in masked_info['passengers']:
                masked_p = p.copy()
                # Mask sensitive fields
                if 'passport_number' in masked_p:
                    masked_p['passport_number'] = '***' + str(masked_p['passport_number'])[-4:] if masked_p['passport_number'] else None
                if 'national_id_number' in masked_p:
                    masked_p['national_id_number'] = '***' + str(masked_p['national_id_number'])[-4:] if masked_p['national_id_number'] else None
                masked_passengers.append(masked_p)
            masked_info['passengers'] = masked_passengers
        
        return format_html('<pre>{}</pre>', json.dumps(masked_info, indent=2, ensure_ascii=False))
    passenger_info_display.short_description = 'Passenger Information'
    
    def passenger_timer_display(self, obj):
        """Display passenger page timer"""
        booking_data = self.get_booking_data(obj)
        
        if not booking_data.get('passenger_page_entered'):
            return 'Timer not started'
        
        entered_time = booking_data.get('passenger_page_entered')
        expired = booking_data.get('passenger_page_expired', False)
        remaining = booking_data.get('remaining_time')
        
        if expired:
            return format_html('<span style="color: red;">⏱ Expired</span>')
        
        if remaining is not None:
            mins = remaining // 60
            secs = remaining % 60
            return format_html('<span style="color: green;">⏱ {}:{} remaining</span>', mins, f"{secs:02d}")
        
        return f"Entered at: {entered_time}"
    passenger_timer_display.short_description = 'Passenger Page Timer'
