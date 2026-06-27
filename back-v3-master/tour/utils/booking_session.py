"""
Simple Booking Session Manager - Sessions Only (No Reference Model)

This implementation uses Django sessions only, without a reference model.
Perfect if you don't need URL sharing/bookmarking features.
"""
from django.utils import timezone
from datetime import timedelta

# Session keys
SESSION_KEY_BOOKING_DATA = 'booking_data'
SESSION_KEY_SEARCH_PARAMS = 'search_params'
SESSION_KEY_ROOM_SELECTION = 'room_selection'  # Includes hotel + room data
SESSION_KEY_FLIGHT_SELECTION = 'flight_selection'
SESSION_KEY_PASSENGER_INFO = 'passenger_info'
SESSION_KEY_BOOKING_STEP = 'booking_step'
SESSION_KEY_PASSENGER_PAGE_ENTERED = 'passenger_page_entered'

# Booking steps (hotel and room are on same page, so no separate hotel step)
BOOKING_STEP_SEARCH = 'search'
BOOKING_STEP_ROOM_SELECTED = 'room_selected'  # Hotel + room selected together
BOOKING_STEP_FLIGHT_SELECTED = 'flight_selected'
BOOKING_STEP_PASSENGER_INFO = 'passenger_info'
BOOKING_STEP_COMPLETE = 'complete'

# Time limits
PASSENGER_PAGE_TIME_LIMIT = 1200  # 20 minutes in seconds


class BookingSessionManager:
    """
    Simple session manager for booking flow.
    Uses Django sessions only - no reference model needed.
    
    Sessions automatically:
    - Survive page refreshes
    - Persist across browser navigation
    - Expire after inactivity (configured in settings)
    """
    
    def __init__(self, request):
        self.request = request
        self.session = request.session
    
    def initialize_booking(self, search_params):
        """
        Initialize a new booking session.
        Called when user first searches for hotels.
        """
        # Ensure session is created
        if not self.session.session_key:
            self.session.create()
        
        self.session[SESSION_KEY_BOOKING_DATA] = {
            'created_at': timezone.now().isoformat(),
            'updated_at': timezone.now().isoformat(),
        }
        self.session[SESSION_KEY_SEARCH_PARAMS] = search_params
        self.session[SESSION_KEY_BOOKING_STEP] = BOOKING_STEP_SEARCH
        self.session.save()
        return self.session.session_key
    
    def get_search_params(self):
        """Get search parameters"""
        return self.session.get(SESSION_KEY_SEARCH_PARAMS, {})
    
    def update_search_params(self, search_params):
        """
        Update search parameters in the session.
        This should be called whenever a new search is performed,
        even if search params already exist.
        """
        # If booking data doesn't exist, initialize it
        if SESSION_KEY_BOOKING_DATA not in self.session:
            if not self.session.session_key:
                self.session.create()
            self.session[SESSION_KEY_BOOKING_DATA] = {
                'created_at': timezone.now().isoformat(),
                'updated_at': timezone.now().isoformat(),
            }
            self.session[SESSION_KEY_BOOKING_STEP] = BOOKING_STEP_SEARCH
        
        # Always update search params
        self.session[SESSION_KEY_SEARCH_PARAMS] = search_params
        self._update_timestamp()
        self.session.save()
    
    def set_room_selection(self, room_data):
        """
        Store room selection (includes hotel + room data since they're on same page).
        room_data should include:
        - hotel_option_id
        - hotel_option_room_type_id (from room options API)
        - package_id
        - departure_id
        - hotel_name, hotel_id (for reference)
        - room_type details
        - rooms array (adults, children)
        - price_pernight (price of all passengers per night)
        - total_price (price_pernight * nights - this is what the user pays)
        """
        self.session[SESSION_KEY_ROOM_SELECTION] = room_data
        self.session[SESSION_KEY_BOOKING_STEP] = BOOKING_STEP_ROOM_SELECTED
        self._update_timestamp()
        self.session.save()
    
    def get_room_selection(self):
        """Get room selection (includes hotel + room data)"""
        return self.session.get(SESSION_KEY_ROOM_SELECTION)
    
    def set_flight_selection(self, flight_data):
        """Store flight selection"""
        self.session[SESSION_KEY_FLIGHT_SELECTION] = flight_data
        self.session[SESSION_KEY_BOOKING_STEP] = BOOKING_STEP_FLIGHT_SELECTED
        self._update_timestamp()
        self.session.save()
    
    def get_flight_selection(self):
        """Get flight selection"""
        return self.session.get(SESSION_KEY_FLIGHT_SELECTION)
    
    def enter_passenger_page(self):
        """
        Mark when user enters passenger info page.
        Timer has been disabled - only sets the booking step.
        """
        self.session[SESSION_KEY_PASSENGER_PAGE_ENTERED] = timezone.now().isoformat()
        self.session[SESSION_KEY_BOOKING_STEP] = BOOKING_STEP_PASSENGER_INFO
        self.session.save()
    
    def set_passenger_info(self, passenger_data):
        """
        Store passenger information.
        This is sensitive data - only stored in session, never in URL.
        """
        self.session[SESSION_KEY_PASSENGER_INFO] = passenger_data
        self._update_timestamp()
        self.session.save()
    
    def get_passenger_info(self):
        """Get passenger information"""
        return self.session.get(SESSION_KEY_PASSENGER_INFO)
    
    def is_passenger_page_expired(self):
        """
        Check if 20 minutes have passed since entering passenger page.
        Timer has been disabled - always returns False.
        """
        return False
    
    def get_remaining_time(self):
        """
        Get remaining time in seconds for passenger page.
        Timer has been disabled - always returns None.
        """
        return None
    
    def get_current_step(self):
        """Get current booking step"""
        return self.session.get(SESSION_KEY_BOOKING_STEP, BOOKING_STEP_SEARCH)
    
    def validate_booking_complete(self):
        """
        Validate that all required steps are complete.
        Returns (is_complete, missing_steps)
        """
        required_steps = [
            (BOOKING_STEP_ROOM_SELECTED, SESSION_KEY_ROOM_SELECTION),
            (BOOKING_STEP_FLIGHT_SELECTED, SESSION_KEY_FLIGHT_SELECTION),
            (BOOKING_STEP_PASSENGER_INFO, SESSION_KEY_PASSENGER_INFO),
        ]
        
        missing = []
        for step, key in required_steps:
            if not self.session.get(key):
                missing.append(step)
        
        return len(missing) == 0, missing
    
    def clear_booking(self):
        """Clear all booking data"""
        keys_to_remove = [
            SESSION_KEY_BOOKING_DATA,
            SESSION_KEY_SEARCH_PARAMS,
            SESSION_KEY_ROOM_SELECTION,
            SESSION_KEY_FLIGHT_SELECTION,
            SESSION_KEY_PASSENGER_INFO,
            SESSION_KEY_BOOKING_STEP,
            SESSION_KEY_PASSENGER_PAGE_ENTERED,
        ]
        for key in keys_to_remove:
            if key in self.session:
                del self.session[key]
        self.session.save()
    
    def get_booking_summary(self):
        """Get a summary of the current booking"""
        is_complete, missing = self.validate_booking_complete()
        room_selection = self.get_room_selection()
        return {
            'step': self.get_current_step(),
            'search_params': self.get_search_params(),
            'room': room_selection,  # Includes hotel + room data
            'flight': self.get_flight_selection(),
            'passenger': self.get_passenger_info(),
            'is_complete': is_complete,
            'missing_steps': missing,
            'passenger_page_expired': False,  # Timer disabled
            'remaining_time': None,  # Timer disabled
        }
    
    def _update_timestamp(self):
        """Update booking timestamp"""
        if SESSION_KEY_BOOKING_DATA in self.session:
            self.session[SESSION_KEY_BOOKING_DATA]['updated_at'] = timezone.now().isoformat()

