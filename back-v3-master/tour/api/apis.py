# tour/apis.py
"""
API views for tour-related endpoints.
APIs handle HTTP requests/responses and delegate to services/selectors.
"""
from typing import List, Dict
from django.core.paginator import Paginator
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from tour.api import selectors, services
from tour.utils.booking_session import BookingSessionManager
from .serializers import (
    HotelRoomsRequestSerializer,
    HotelRoomsResponseSerializer,
    TourHotelSearchRequestSerializer,
    TourHotelSearchResponseSerializer,
)


class TourHotelSearchView(APIView):
    """
    Search hotels for tour packages with filtering by origin, destination, 
    departure_date, time ranges, amenities, and rating.
    """

    @swagger_auto_schema(
        operation_summary="Search hotels for tour packages",
        operation_description="""
        Search hotels for tour packages with filtering and sorting options.
        
        **Room Validation Rules:**
        - Maximum 6 rooms per booking
        - Maximum 4 adults per room
        - Maximum 2 children per room
        - Maximum 10 total guests (adults + children) across all rooms
        - Child age must be between 0 and 12 years
        
        **Sort Options:**
        - `low_to_high`: Sort by price (lowest first)
        - `high_to_low`: Sort by price (highest first)
        - `popularrating`: Sort by average review rating (highest first)
        
        **Static Filters:** Filters remain static based on origin, destination, 
        departure_date, and room options availability.
        """,
        request_body=TourHotelSearchRequestSerializer,
        responses={200: TourHotelSearchResponseSerializer},
    )
    def post(self, request, *args, **kwargs):
        serializer = TourHotelSearchRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data

        # Extract search parameters
        origin = payload["origin"]
        destination = payload["destination"]
        departure_date = payload["departure_date"]
        rooms = payload["rooms"]
        
        # Initialize or update session with search parameters
        # Always update search params, even if they already exist
        manager = BookingSessionManager(request)
        manager.update_search_params({
            'origin': origin,
            'destination': destination,
            'departure_date': departure_date,
            'rooms': rooms,
        })
        
        # Extract filters
        agency_services = payload.get("agency_services", [])
        providers = payload.get("providers", [])
        durations = payload.get("durations", [])
        meal_plans = payload.get("meal_plans", [])
        min_rating = payload.get("min_rating", 0)
        min_price = payload.get("min_price")
        max_price = payload.get("max_price")
        sort_by = payload.get("sort_by", "low_to_high")
        
        try:
            page = int(request.query_params.get("page", 1))
        except (ValueError, TypeError):
            page = 1

        # Get base data
        packages = selectors.get_packages_by_origin_destination(origin, destination)
        departures = selectors.get_departures_by_packages_and_date(packages, departure_date)
        package_ids = list(departures.values_list('flight_option__package_id', flat=True).distinct())
        
        # Get hotel options with room availability check
        hotel_options = selectors.get_hotel_options_by_packages(package_ids)
        available_hotel_option_ids, room_types_by_hotel_option = \
            selectors.get_available_hotel_options_for_rooms(hotel_options, rooms)
        
        # Filter to only available hotel options
        if available_hotel_option_ids:
            hotel_options = hotel_options.filter(id__in=available_hotel_option_ids)
        else:
            hotel_options = hotel_options.none()
        
        # Build static filters (before applying user filters)
        filters_data = self._build_static_filters(
            packages, hotel_options, available_hotel_option_ids
        )
        
        # Apply user filters
        hotel_options = self._apply_filters(
            hotel_options,
            agency_services,
            providers,
            durations,
            meal_plans,
            min_rating
        )
        
        # Build results
        results = self._build_hotel_results(
            hotel_options, rooms, request, departures, departure_date
        )
        
        # Apply price filtering
        results = services.filter_results_by_price(results, min_price, max_price)
        
        # Sort results
        results = services.sort_hotel_results(results, sort_by)
        
        # Paginate
        pagination_data, page_results = self._paginate_results(results, page)
        
        return Response({
            "results": page_results,
            "pagination": pagination_data,
            "filters": filters_data,
            "sort_by": sort_by
        }, status=status.HTTP_200_OK)
    
    def _build_static_filters(
        self, 
        packages, 
        hotel_options, 
        available_hotel_option_ids
    ) -> Dict:
        """Build static filters based on origin, destination, and date."""
        # Get available providers
        available_providers = selectors.get_available_providers(packages, hotel_options)
        
        # Get available agency services
        available_package_ids = set()
        if available_hotel_option_ids:
            available_package_ids = set(
                hotel_options.values_list('stop__package_id', flat=True).distinct()
            )
        available_agency_services = selectors.get_available_agency_services(available_package_ids)
        
        # Get available durations
        formatted_durations = selectors.get_available_durations(packages, hotel_options)
        
        # Get price range
        price_range = selectors.get_price_range(available_hotel_option_ids)
        
        # Get available meal plans
        meal_plans_set = selectors.get_available_meal_plans(hotel_options)
        available_meal_plans = services.format_meal_plans(meal_plans_set)
        
        return services.build_filters_data(
            available_providers,
            available_agency_services,
            formatted_durations,
            available_meal_plans,
            price_range
        )
    
    def _apply_filters(
        self,
        hotel_options,
        agency_services: List[str],
        providers: List[str],
        durations: List[str],
        meal_plans: List[str],
        min_rating: int
    ):
        """Apply all user-selected filters."""
        hotel_options = selectors.filter_hotel_options_by_rating(hotel_options, min_rating)
        hotel_options = selectors.filter_hotel_options_by_agency_services(hotel_options, agency_services)
        hotel_options = selectors.filter_hotel_options_by_providers(hotel_options, providers)
        hotel_options = selectors.filter_hotel_options_by_durations(hotel_options, durations)
        hotel_options = selectors.filter_hotel_options_by_meal_plans(hotel_options, meal_plans)
        return hotel_options
    
    def _build_hotel_results(
        self,
        hotel_options,
        rooms: List[Dict],
        request,
        departures,
        departure_date: str
    ) -> List[Dict]:
        """Build list of hotel results."""
        # Get unique (hotel, package) combinations
        hotel_package_combinations = hotel_options.values(
            'hotel_id', 'stop__package_id'
        ).distinct()
        
        # Get hotels dict - evaluate QuerySet to ensure relationships are loaded
        hotel_ids = list(hotel_options.values_list("hotel_id", flat=True).distinct())
        hotels = selectors.get_hotels_by_ids(hotel_ids)
        # Convert to list to ensure all relationships are loaded
        hotels_list = list(hotels)
        hotels_dict = {hotel.id: hotel for hotel in hotels_list}
        
        results = []
        for combo in hotel_package_combinations:
            hotel_id = combo['hotel_id']
            package_id = combo['stop__package_id']
            
            if not hotel_id or not package_id:
                continue
            
            hotel = hotels_dict.get(hotel_id)
            if not hotel:
                continue
            
            # Get hotel options for this combination
            combo_hotel_options = hotel_options.filter(
                hotel_id=hotel_id,
                stop__package_id=package_id
            ).select_related('stop').prefetch_related('room_types__room_type', 'stop__package')
            
            if not combo_hotel_options.exists():
                continue
            
            first_hotel_option = combo_hotel_options.first()
            
            # Get matching departure
            matching_dep = departures.filter(
                flight_option__package_id=package_id,
                departure_date_jalali=departure_date
            ).first()
            
            # Build result
            result = services.build_hotel_result(
                hotel, first_hotel_option, package_id, rooms, request, matching_dep
            )
            
            if result:
                results.append(result)
        
        return results
    
    def _paginate_results(self, results: List[Dict], page: int):
        """Paginate results and return pagination data."""
        paginator = Paginator(results, 20)
        try:
            page_obj = paginator.page(page)
        except:
            page_obj = paginator.page(1)
        
        pagination_data = {
            "current_page": page_obj.number,
            "total_pages": paginator.num_pages,
            "total_hotels": paginator.count,
            "has_next": page_obj.has_next(),
            "has_previous": page_obj.has_previous(),
            "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
            "previous_page": page_obj.previous_page_number() if page_obj.has_previous() else None
        }
        
        return pagination_data, page_obj.object_list


class HotelRoomsView(APIView):
    """Fetch room options for hotels based on hotel IDs."""

    @swagger_auto_schema(
        operation_summary="Fetch room options for hotels",
        request_body=HotelRoomsRequestSerializer,
        responses={200: HotelRoomsResponseSerializer},
    )
    def post(self, request, *args, **kwargs):
        serializer = HotelRoomsRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data

        hotel_option_ids = payload["hotel_ids"]  # These are hotel option IDs
        rooms = payload["rooms"]
        
        # Get hotel options by their IDs (hotel option IDs)
        hotel_options = selectors.get_hotel_options_by_ids(hotel_option_ids)
        
        # Get nights from departure
        nights = self._get_nights_from_departures(hotel_options)
        
        # Build room options
        room_options = self._build_room_options(hotel_options, rooms, nights)
        
        return Response({
            "room_options": room_options
        }, status=status.HTTP_200_OK)
    
    def _get_nights_from_departures(self, hotel_options) -> int:
        """Get nights from the first available departure."""
        from tour.models import Departure
        
        hotel_packages = set()
        for option in hotel_options:
            if option.stop and option.stop.package:
                hotel_packages.add(option.stop.package)
        
        matching_dep = Departure.objects.filter(
            flight_option__package__in=hotel_packages
        ).order_by('departure_date_jalali').first()
        
        if matching_dep:
            return services.calculate_nights_from_departure(matching_dep)
        
        return 1
    
    def _build_room_options(self, hotel_options, rooms: List[Dict], nights: int):
        """Build room options for all hotel options and rooms."""
        from tour.models import Departure
        
        room_options = []
        seen_combinations = set()
        
        hotel_option_room_types = selectors.get_hotel_option_room_types(
            list(hotel_options.values_list('id', flat=True))
        )
        
        for hotel_option_room_type in hotel_option_room_types:
            option = hotel_option_room_type.hotel_option
            
            # Get package and departure IDs
            package_id = None
            departure_id = None
            if option.stop and option.stop.package:
                package_id = option.stop.package.id
                matching_departure = Departure.objects.filter(
                    flight_option__package=option.stop.package
                ).order_by('departure_date_jalali').first()
                if matching_departure:
                    departure_id = matching_departure.id
            
            for room in rooms:
                room_option = services.build_room_option(
                    hotel_option_room_type,
                    room,
                    nights,
                    package_id,
                    departure_id
                )
                
                if room_option:
                    # Check for duplicates
                    combo_key = (
                        option.id,
                        hotel_option_room_type.room_type.id,
                        room["adults"],
                        len([c for c in room.get("children", []) if c.get("age", 0) >= 2]),
                        len([c for c in room.get("children", []) if c.get("age", 0) < 2])
                    )
                    if combo_key not in seen_combinations:
                        seen_combinations.add(combo_key)
                        room_options.append(room_option)
        
        return room_options


class HotelRoomsViewV2(APIView):
    """Fetch room options for hotels based on hotel option IDs (Version 2)."""

    @swagger_auto_schema(
        operation_summary="Fetch room options for hotels (V2)",
        operation_description="Version 2 of the hotel rooms search API. Fetches room options based on hotel option IDs.",
        request_body=HotelRoomsRequestSerializer,
        responses={200: HotelRoomsResponseSerializer},
    )
    def post(self, request, *args, **kwargs):
        serializer = HotelRoomsRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data

        hotel_option_ids = payload["hotel_ids"]  # These are hotel option IDs
        rooms = payload["rooms"]
        
        # Get hotel options by their IDs (hotel option IDs)
        hotel_options = selectors.get_hotel_options_by_ids(hotel_option_ids)
        
        # Get nights from departure
        nights = self._get_nights_from_departures(hotel_options)
        
        # Build room options
        room_options = self._build_room_options(hotel_options, rooms, nights)
        
        return Response({
            "room_options": room_options
        }, status=status.HTTP_200_OK)
    
    def _get_nights_from_departures(self, hotel_options) -> int:
        """Get nights from the first available departure."""
        from tour.models import Departure
        
        hotel_packages = set()
        for option in hotel_options:
            if option.stop and option.stop.package:
                hotel_packages.add(option.stop.package)
        
        matching_dep = Departure.objects.filter(
            flight_option__package__in=hotel_packages
        ).order_by('departure_date_jalali').first()
        
        if matching_dep:
            return services.calculate_nights_from_departure(matching_dep)
        
        return 1
    
    def _build_room_options(self, hotel_options, rooms: List[Dict], nights: int):
        """Build room options for all hotel options and rooms.
        
        Each room_option represents a complete arrangement for all input rooms,
        with room_types grouped by similarity and counts added.
        """
        from tour.models import Departure
        from itertools import product
        
        room_options = []
        seen_arrangements = set()
        
        hotel_option_room_types = selectors.get_hotel_option_room_types(
            list(hotel_options.values_list('id', flat=True))
        )
        
        # Group room types by hotel option
        room_types_by_option = {}
        for hotel_option_room_type in hotel_option_room_types:
            option_id = hotel_option_room_type.hotel_option.id
            if option_id not in room_types_by_option:
                room_types_by_option[option_id] = {
                    'option': hotel_option_room_type.hotel_option,
                    'room_types': []
                }
            room_types_by_option[option_id]['room_types'].append(hotel_option_room_type)
        
        # Process each hotel option
        for option_id, option_data in room_types_by_option.items():
            option = option_data['option']
            available_room_types = option_data['room_types']
            
            # Get package and departure IDs
            package_id = None
            departure_id = None
            if option.stop and option.stop.package:
                package_id = option.stop.package.id
                matching_departure = Departure.objects.filter(
                    flight_option__package=option.stop.package
                ).order_by('departure_date_jalali').first()
                if matching_departure:
                    departure_id = matching_departure.id
            
            # Generate all possible arrangements
            # Each arrangement is a tuple of room_type assignments for each input room
            valid_room_types_per_input_room = []
            for room in rooms:
                valid_types = []
                for hotel_option_room_type in available_room_types:
                    if services.room_fits_room_type(room, hotel_option_room_type):
                        valid_types.append(hotel_option_room_type)
                valid_room_types_per_input_room.append(valid_types)
            
            # Generate all combinations of room type assignments
            for arrangement in product(*valid_room_types_per_input_room):
                # Build the complete arrangement with grouped room types
                room_option = services.build_complete_room_option(
                    option,
                    arrangement,
                    rooms,
                    nights,
                    package_id,
                    departure_id
                )
                
                if room_option:
                    # Create a unique key for this arrangement
                    # Sort room type IDs to handle same arrangements in different order
                    arrangement_key = (
                        option.id,
                        package_id,
                        departure_id,
                        tuple(sorted([rt.id for rt in arrangement]))
                    )
                    
                    if arrangement_key not in seen_arrangements:
                        seen_arrangements.add(arrangement_key)
                        room_options.append(room_option)
        
        return room_options


class RoomSelectionSaveView(APIView):
    """Save room selection to session."""
    
    @swagger_auto_schema(
        operation_summary="Save room selection to session",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['hotel_option_id', 'package_id', 'departure_id', 'room_types', 'price_pernight', 'total_price'],
            properties={
                'hotel_option_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Hotel option ID'),
                'package_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Package ID'),
                'departure_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Departure ID'),
                'room_types': openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    description='Array of room types selected',
                    items=openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        properties={
                            'name': openapi.Schema(type=openapi.TYPE_STRING, description='Room type name'),
                            'bed_configuration': openapi.Schema(type=openapi.TYPE_STRING, description='Bed configuration'),
                            'count': openapi.Schema(type=openapi.TYPE_INTEGER, description='Number of rooms of this type'),
                            'hotel_option_room_type_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Hotel option room type ID'),
                        }
                    )
                ),
                'price_pernight': openapi.Schema(type=openapi.TYPE_INTEGER, description='Price of all passengers per night'),
                'total_price': openapi.Schema(type=openapi.TYPE_INTEGER, description='Total price (price per night multiplied by duration nights)'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='Price breakdown message'),
                'hotel_name': openapi.Schema(type=openapi.TYPE_STRING, description='Hotel name (optional, for reference)'),
            }
        ),
        responses={200: openapi.Response(description="Room selection saved")}
    )
    def post(self, request, *args, **kwargs):
        manager = BookingSessionManager(request)
        
        if not manager.get_search_params():
            return Response(
                {'error': 'Please search for hotels first'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Extract room_types array from request
        room_types = request.data.get('room_types', [])
        
        # For backward compatibility, if room_types is not provided but hotel_option_room_type_id is,
        # create a single room_type entry
        if not room_types and request.data.get('hotel_option_room_type_id'):
            room_types = [{
                'hotel_option_room_type_id': request.data.get('hotel_option_room_type_id'),
                'name': request.data.get('room_type_name', ''),
                'bed_configuration': '',
                'count': 1
            }]
        
        room_data = {
            'hotel_option_id': request.data.get('hotel_option_id'),
            'package_id': request.data.get('package_id'),
            'departure_id': request.data.get('departure_id'),
            'room_types': room_types,
            'price_pernight': request.data.get('price_pernight'),
            'total_price': request.data.get('total_price'),
            'message': request.data.get('message'),
            'hotel_name': request.data.get('hotel_name'),
        }
        
        manager.set_room_selection(room_data)
        
        return Response({
            'message': 'Room selection saved',
            'step': manager.get_current_step()
        }, status=status.HTTP_200_OK)


class TourFlightOptionsView(APIView):
    """Fetch flight options for a tour package."""

    @swagger_auto_schema(
        operation_summary="Get flight options for a tour package",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['package_id', 'hotel_option_id', 'departure_id'],
            properties={
                'package_id': openapi.Schema(type=openapi.TYPE_INTEGER),
                'hotel_option_id': openapi.Schema(type=openapi.TYPE_INTEGER),
                'departure_id': openapi.Schema(type=openapi.TYPE_INTEGER),
            }
        ),
        responses={200: openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'flight_options': openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    items=openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        properties={
                            'id': openapi.Schema(type=openapi.TYPE_INTEGER),
                            'routes': openapi.Schema(
                                type=openapi.TYPE_ARRAY,
                                items=openapi.Schema(type=openapi.TYPE_OBJECT)
                            )
                        }
                    )
                ),
                'package': openapi.Schema(type=openapi.TYPE_OBJECT),
                'departure': openapi.Schema(type=openapi.TYPE_OBJECT),
                'hotel': openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    description='Hotel information section',
                    properties={
                        'name': openapi.Schema(type=openapi.TYPE_STRING, description='Name of the selected hotel')
                    }
                )
            }
        )}
    )
    def post(self, request, *args, **kwargs):
        package_id = request.data.get('package_id')
        hotel_option_id = request.data.get('hotel_option_id')
        departure_id = request.data.get('departure_id')

        if not all([package_id, hotel_option_id, departure_id]):
            return Response(
                {'error': 'package_id, hotel_option_id, and departure_id are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Validate booking session
        manager = BookingSessionManager(request)
        if not manager.get_room_selection():
            return Response(
                {'error': 'Please select a room first'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            package = selectors.get_package_by_id(package_id)
            departure = selectors.get_departure_by_id(departure_id, package)
            hotel_option_room_type = selectors.get_hotel_option_room_type_by_id(hotel_option_id)
            flight_options = selectors.get_flight_options_by_package(package)
            
            # Calculate nights
            nights = services.calculate_nights_from_departure(departure)
            
            # Build response
            response_data = services.build_flight_options_response(
                flight_options,
                hotel_option_room_type,
                package,
                departure,
                nights
            )
            
            return Response(response_data, status=status.HTTP_200_OK)

        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_404_NOT_FOUND if 'not found' in str(e).lower() 
                else status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class FlightSelectionSaveView(APIView):
    """Save flight selection to session."""
    
    @swagger_auto_schema(
        operation_summary="Save flight selection to session",
        operation_description="Saves selected flight options to session. package_id and departure_id are retrieved from the room selection saved earlier.",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['flight_option_ids'],
            properties={
                'flight_option_ids': openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    items=openapi.Schema(type=openapi.TYPE_INTEGER),
                    description='List of selected flight option IDs'
                ),
            }
        ),
        responses={200: openapi.Response(description="Flight selection saved")}
    )
    def post(self, request):
        manager = BookingSessionManager(request)
        
        # Get room selection to retrieve package_id and departure_id
        room_selection = manager.get_room_selection()
        if not room_selection:
            return Response(
                {'error': 'Please select a room first'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Get package_id and departure_id from room selection
        package_id = room_selection.get('package_id')
        departure_id = room_selection.get('departure_id')
        
        if not package_id or not departure_id:
            return Response(
                {'error': 'Room selection is missing package_id or departure_id'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        flight_data = {
            'flight_option_ids': request.data.get('flight_option_ids', []),
            'package_id': package_id,
            'departure_id': departure_id,
        }
        
        manager.set_flight_selection(flight_data)
        
        return Response({
            'message': 'Flight selection saved',
            'step': manager.get_current_step()
        }, status=status.HTTP_200_OK)


class PassengerInfoSaveView(APIView):
    """Save passenger information to session."""
    
    @swagger_auto_schema(
        operation_summary="Save passenger information to session",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['passengers'],
            properties={
                'passengers': openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    items=openapi.Schema(type=openapi.TYPE_OBJECT)
                ),
            }
        ),
        responses={200: openapi.Response(description="Passenger info saved")}
    )
    def post(self, request):
        manager = BookingSessionManager(request)
        
        passenger_data = {
            'passengers': request.data.get('passengers', []),
        }
        
        manager.set_passenger_info(passenger_data)
        
        return Response({
            'message': 'Passenger information saved',
            'step': manager.get_current_step()
        }, status=status.HTTP_200_OK)


class BookingSessionSummaryView(APIView):
    """Get current booking session summary."""
    
    @swagger_auto_schema(
        operation_summary="Get booking session summary",
        responses={200: openapi.Response(description="Booking session data")}
    )
    def get(self, request):
        manager = BookingSessionManager(request)
        summary = manager.get_booking_summary()
        
        return Response(summary, status=status.HTTP_200_OK)