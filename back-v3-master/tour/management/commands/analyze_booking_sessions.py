"""
Management command to analyze booking sessions
Usage: python manage.py analyze_booking_sessions
"""
from django.core.management.base import BaseCommand
from django.contrib.sessions.models import Session
from django.utils import timezone
from datetime import timedelta
from tour.admin import get_booking_data_from_session


class Command(BaseCommand):
    help = 'Analyze booking sessions and show statistics'

    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=1,
            help='Number of days to analyze (default: 1)',
        )
        parser.add_argument(
            '--active-only',
            action='store_true',
            help='Only show active (non-expired) sessions',
        )

    def handle(self, *args, **options):
        days = options['days']
        active_only = options['active_only']
        
        cutoff_date = timezone.now() - timedelta(days=days)
        
        # Get sessions
        if active_only:
            sessions = Session.objects.filter(expire_date__gt=timezone.now())
        else:
            sessions = Session.objects.filter(expire_date__gt=cutoff_date)
        
        total_sessions = sessions.count()
        
        # Analyze booking sessions
        booking_sessions = []
        step_counts = {
            'search': 0,
            'room_selected': 0,
            'flight_selected': 0,
            'passenger_info': 0,
        }
        
        has_room = 0
        has_flight = 0
        has_passenger = 0
        expired_timers = 0
        
        for session in sessions:
            booking_data = get_booking_data_from_session(session)
            
            # Check if this is a booking session
            if booking_data.get('search_params') or booking_data.get('room_selection'):
                booking_sessions.append(booking_data)
                
                step = booking_data.get('booking_step', 'search')
                if step in step_counts:
                    step_counts[step] += 1
                
                if booking_data.get('room_selection'):
                    has_room += 1
                if booking_data.get('flight_selection'):
                    has_flight += 1
                if booking_data.get('passenger_info'):
                    has_passenger += 1
                if booking_data.get('passenger_page_expired'):
                    expired_timers += 1
        
        # Display statistics
        self.stdout.write(self.style.SUCCESS('\n=== Booking Session Analytics ===\n'))
        self.stdout.write(f'Total Sessions (last {days} days): {total_sessions}')
        self.stdout.write(f'Booking Sessions: {len(booking_sessions)}\n')
        
        self.stdout.write(self.style.SUCCESS('Booking Steps:'))
        self.stdout.write(f'  - Search: {step_counts["search"]}')
        self.stdout.write(f'  - Room Selected: {step_counts["room_selected"]}')
        self.stdout.write(f'  - Flight Selected: {step_counts["flight_selected"]}')
        self.stdout.write(f'  - Passenger Info: {step_counts["passenger_info"]}\n')
        
        self.stdout.write(self.style.SUCCESS('Completion Status:'))
        self.stdout.write(f'  - Has Room Selection: {has_room}')
        self.stdout.write(f'  - Has Flight Selection: {has_flight}')
        self.stdout.write(f'  - Has Passenger Info: {has_passenger}')
        self.stdout.write(f'  - Passenger Timer Expired: {expired_timers}\n')
        
        # Calculate conversion rates
        if len(booking_sessions) > 0:
            self.stdout.write(self.style.SUCCESS('Conversion Rates:'))
            self.stdout.write(f'  - Room Selection: {(has_room/len(booking_sessions)*100):.1f}%')
            self.stdout.write(f'  - Flight Selection: {(has_flight/len(booking_sessions)*100):.1f}%')
            self.stdout.write(f'  - Passenger Info: {(has_passenger/len(booking_sessions)*100):.1f}%')
            
            if has_passenger > 0:
                self.stdout.write(f'  - Timer Expiration Rate: {(expired_timers/has_passenger*100):.1f}%')
        
        self.stdout.write('\n')


























