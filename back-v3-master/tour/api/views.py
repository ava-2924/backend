from django.db.models import Q
from django.utils.text import slugify
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from tour.models import Departure, TourPackage, TourPackageStop, HotelOption, HotelOptionRoomType, FlightOption, AgencyService, TourPackageAgencyService, Agency
from accommodations.models import Hotel, HotelImage
from core.utils import PERSIAN_MONTH_NAMES
from django.core.paginator import Paginator
import jdatetime

# Persian translations for meal plans
MEAL_PLAN_PERSIAN = {
    'RO': 'فقط اتاق',
    'BB': 'صبحانه',
    'HB': 'نیمه پانسیون',
    'FB': 'تمام پانسیون',
    'AI': 'همه چیز شامل'
}
from .serializers import (
    HotelRoomsRequestSerializer,
    HotelRoomsResponseSerializer,
    TourHotelSearchRequestSerializer,
    TourHotelSearchResponseSerializer,
)


class TourHotelSearchView(APIView):
    """
    Search hotels for tour packages with filtering by origin, destination, departure_date, time ranges, amenities, and rating.
    Returns detailed hotel information with pricing based on rooms, adults, and children.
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
        - `popularrating`: Sort by average review rating (highest first). Hotels without reviews appear at the end.
        
        **Price Range Filtering:**
        - `min_price`: Filter hotels with price per night greater than or equal to this value
        - `max_price`: Filter hotels with price per night less than or equal to this value
        
        **Static Filters in Response:**
        The API returns static filters (`filters` object) based ONLY on origin, destination, departure_date, and room options availability:
        - `providers`: Available agency/provider names for the given origin, destination, departure_date, and room options (returned as key-value pairs where key=provider name, value=provider name)
        - `agency_services`: Available agency services from tour packages (returned as key-value pairs where key=service name key, value=service name). These are agency services with show_in_hotel_search_api=True from tour packages.
        - `durations`: Available tour package durations for the given origin, destination, departure_date, and room options (returned as key-value pairs where key=duration number, value=formatted string like "3 شب")
        - `meal_plans`: Available meal plans from hotel options matching origin, destination, departure_date, and room options (returned as key-value pairs where key=meal code like 'BB', value=Persian name like 'صبحانه')
        - `price_range`: Min/max price range for hotels matching origin, destination, departure_date, and room options
        - `sort_by`: Available sort options (returned as key-value pairs where key=sort code like 'low_to_high', value=Persian name like 'کم به زیاد')
        
        **Important:** These filters do NOT change when other filters (agency_services, min_rating, price) are applied. They remain static based solely on the origin, destination, departure_date, and room options availability. Hotels without available room options for the requested room arrangement are excluded from both results and filters.
        
        **Example Request with All Filters:**
        ```json
        {
          "origin": "تهران",
          "destination": "استانبول",
          "departure_date": "1404-09-22",
          "rooms": [
            {
              "adults": 2,
              "children": [{"age": 5}, {"age": 8}]
            },
            {
              "adults": 1,
              "children": []
            }
          ],
          "agency_services": ["official-tour-guide"],
          "providers": ["agency-chekavak"],
          "durations": ["3", "4"],
          "meal_plans": ["BB"],
          "min_rating": 4,
          "min_price": 100000,
          "max_price": 500000,
          "sort_by": "low_to_high"
        }
        ```
        """,
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['origin', 'destination', 'departure_date', 'rooms'],
            properties={
                'origin': openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description='Origin city name (e.g., "تهران")',
                    example='تهران'
                ),
                'destination': openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description='Destination city name (e.g., "استانبول")',
                    example='استانبول'
                ),
                'departure_date': openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description='Departure date in Jalali format YYYY-MM-DD (e.g., "1404-09-22")',
                    example='1404-09-22'
                ),
                'rooms': openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    description='List of rooms with adults and children. Maximum 6 rooms allowed.',
                    min_items=1,
                    max_items=6,
                    items=openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        required=['adults'],
                        properties={
                            'adults': openapi.Schema(
                                type=openapi.TYPE_INTEGER,
                                description='Number of adults per room. Minimum: 1, Maximum: 4',
                                minimum=1,
                                maximum=4,
                                example=4
                            ),
                            'children': openapi.Schema(
                                type=openapi.TYPE_ARRAY,
                                description='List of children per room. Maximum 2 children per room. Child age must be between 0 and 12.',
                                max_items=2,
                                items=openapi.Schema(
                                    type=openapi.TYPE_OBJECT,
                                    required=['age'],
                                    properties={
                                        'age': openapi.Schema(
                                            type=openapi.TYPE_INTEGER,
                                            description='Child age (0-12 years)',
                                            minimum=0,
                                            maximum=12,
                                            example=12
                                        )
                                    }
                                ),
                                example=[{'age': 12}]
                            )
                        }
                    ),
                    example=[
                        {
                            'adults': 2,
                            'children': [{'age': 5}, {'age': 8}]
                        },
                        {
                            'adults': 1,
                            'children': []
                        }
                    ]
                ),
                'agency_services': openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    description='List of agency service slugs/keys to filter by. These filter by agency services from tour packages (where show_in_hotel_search_api=True). Use the slug values from the filters.agency_services response.',
                    items=openapi.Schema(type=openapi.TYPE_STRING),
                    example=['official-tour-guide', 'airport-transfer']
                ),
                'providers': openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    description='List of provider/agency slugs/keys to filter by. Use the key from filters.providers response.',
                    items=openapi.Schema(type=openapi.TYPE_STRING),
                    example=['agency-chekavak', 'agency-3']
                ),
                'durations': openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    description='List of duration keys to filter by. Use the key from filters.durations response (e.g., ["3", "4"] for 3 nights, 4 nights).',
                    items=openapi.Schema(type=openapi.TYPE_STRING),
                    example=['3', '4']
                ),
                'meal_plans': openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    description='List of meal plan keys to filter by. Use the key from filters.meal_plans response (e.g., ["BB", "HB"] for breakfast, half board).',
                    items=openapi.Schema(type=openapi.TYPE_STRING),
                    example=['BB', 'HB']
                ),
                'min_rating': openapi.Schema(
                    type=openapi.TYPE_INTEGER,
                    description='Minimum star rating filter (0-5 stars). Filters hotels based on their star rating.',
                    minimum=0,
                    maximum=5,
                    default=0,
                    example=4
                ),
                'min_price': openapi.Schema(
                    type=openapi.TYPE_INTEGER,
                    description='Minimum price per night filter. Only hotels with price per night greater than or equal to this value will be returned.',
                    minimum=0,
                    example=100000
                ),
                'max_price': openapi.Schema(
                    type=openapi.TYPE_INTEGER,
                    description='Maximum price per night filter. Only hotels with price per night less than or equal to this value will be returned.',
                    minimum=0,
                    example=500000
                ),
                'sort_by': openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description='Sort order for results. Options: "low_to_high" (price lowest first), "high_to_low" (price highest first), "popularrating" (review rating highest first)',
                    enum=['low_to_high', 'high_to_low', 'popularrating'],
                    default='low_to_high',
                    example='low_to_high'
                )
            }
        ),
        responses={
            200: openapi.Response(
                description='Hotel search results with filters',
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'results': openapi.Schema(
                            type=openapi.TYPE_ARRAY,
                            description='List of hotel search results',
                            items=openapi.Schema(
                                type=openapi.TYPE_OBJECT,
                                properties={
                                    'id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Hotel option ID'),
                                    'name': openapi.Schema(type=openapi.TYPE_STRING, description='Hotel name'),
                                    'city': openapi.Schema(type=openapi.TYPE_STRING, description='City name'),
                                    'city_slug': openapi.Schema(type=openapi.TYPE_STRING, description='Slug of the hotel\'s city'),
                                    'stars': openapi.Schema(type=openapi.TYPE_INTEGER, description='Hotel star rating'),
                                    'primary_image': openapi.Schema(type=openapi.TYPE_STRING, nullable=True, description='Primary image URL'),
                                    'images': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING), description='List of image URLs'),
                                    'external_ratings': openapi.Schema(
                                        type=openapi.TYPE_OBJECT,
                                        properties={
                                            'average_rating': openapi.Schema(type=openapi.TYPE_NUMBER, nullable=True),
                                            'total_sites': openapi.Schema(type=openapi.TYPE_INTEGER),
                                            'total_review_count': openapi.Schema(type=openapi.TYPE_INTEGER),
                                            'reviews': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT))
                                        }
                                    ),
                                    'tags': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING)),
                                    'amenities': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING), description='List of amenity names for this hotel'),
                                    'seo': openapi.Schema(
                                        type=openapi.TYPE_OBJECT,
                                        properties={
                                            'title': openapi.Schema(type=openapi.TYPE_STRING),
                                            'description': openapi.Schema(type=openapi.TYPE_STRING),
                                            'keywords': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING))
                                        }
                                    ),
                                    'sponsored': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                                    'refundable': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                                    'lat': openapi.Schema(type=openapi.TYPE_STRING, nullable=True),
                                    'lng': openapi.Schema(type=openapi.TYPE_STRING, nullable=True),
                                    'currency': openapi.Schema(type=openapi.TYPE_STRING),
                                    'price_per_night': openapi.Schema(type=openapi.TYPE_INTEGER),
                                    'total_price': openapi.Schema(
                                        type=openapi.TYPE_OBJECT,
                                        properties={
                                            'base_price': openapi.Schema(type=openapi.TYPE_INTEGER),
                                            'price_per_night': openapi.Schema(type=openapi.TYPE_INTEGER),
                                            'nights': openapi.Schema(type=openapi.TYPE_INTEGER),
                                            'rooms': openapi.Schema(type=openapi.TYPE_INTEGER),
                                            'adults': openapi.Schema(type=openapi.TYPE_INTEGER),
                                            'children': openapi.Schema(type=openapi.TYPE_INTEGER),
                                            'currency': openapi.Schema(type=openapi.TYPE_STRING)
                                        }
                                    ),
                                    'providers': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING)),
                                    'time_range': openapi.Schema(
                                        type=openapi.TYPE_OBJECT,
                                        properties={
                                            'departure_date': openapi.Schema(type=openapi.TYPE_STRING),
                                            'end_date': openapi.Schema(type=openapi.TYPE_STRING),
                                            'duration': openapi.Schema(type=openapi.TYPE_INTEGER)
                                        }
                                    ),
                                    'agency_services': openapi.Schema(
                                        type=openapi.TYPE_ARRAY,
                                        items=openapi.Schema(
                                            type=openapi.TYPE_OBJECT,
                                            properties={
                                                'name': openapi.Schema(type=openapi.TYPE_STRING)
                                            }
                                        ),
                                        description='Agency services for this hotel (services with show_in_hotel_search_api=True)'
                                    ),
                                    'meal_plan': openapi.Schema(type=openapi.TYPE_STRING, nullable=True, description='Meal plan in Persian')
                                }
                            )
                        ),
                        'pagination': openapi.Schema(
                            type=openapi.TYPE_OBJECT,
                            properties={
                                'current_page': openapi.Schema(type=openapi.TYPE_INTEGER),
                                'total_pages': openapi.Schema(type=openapi.TYPE_INTEGER),
                                'total_hotels': openapi.Schema(type=openapi.TYPE_INTEGER),
                                'has_next': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                                'has_previous': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                                'next_page': openapi.Schema(type=openapi.TYPE_INTEGER, nullable=True),
                                'previous_page': openapi.Schema(type=openapi.TYPE_INTEGER, nullable=True)
                            }
                        ),
                        'filters': openapi.Schema(
                            type=openapi.TYPE_OBJECT,
                            description='Static filters based on origin, destination, departure_date, and room availability',
                            properties={
                                'providers': openapi.Schema(
                                    type=openapi.TYPE_ARRAY,
                                    items=openapi.Schema(
                                        type=openapi.TYPE_OBJECT,
                                        properties={
                                            'key': openapi.Schema(type=openapi.TYPE_STRING),
                                            'value': openapi.Schema(type=openapi.TYPE_STRING)
                                        }
                                    )
                                ),
                                'agency_services': openapi.Schema(
                                    type=openapi.TYPE_ARRAY,
                                    items=openapi.Schema(
                                        type=openapi.TYPE_OBJECT,
                                        properties={
                                            'key': openapi.Schema(type=openapi.TYPE_STRING),
                                            'value': openapi.Schema(type=openapi.TYPE_STRING)
                                        }
                                    )
                                ),
                                'durations': openapi.Schema(
                                    type=openapi.TYPE_ARRAY,
                                    items=openapi.Schema(
                                        type=openapi.TYPE_OBJECT,
                                        properties={
                                            'key': openapi.Schema(type=openapi.TYPE_STRING),
                                            'value': openapi.Schema(type=openapi.TYPE_STRING)
                                        }
                                    )
                                ),
                                'meal_plans': openapi.Schema(
                                    type=openapi.TYPE_ARRAY,
                                    items=openapi.Schema(
                                        type=openapi.TYPE_OBJECT,
                                        properties={
                                            'key': openapi.Schema(type=openapi.TYPE_STRING),
                                            'value': openapi.Schema(type=openapi.TYPE_STRING)
                                        }
                                    )
                                ),
                                'price_range': openapi.Schema(
                                    type=openapi.TYPE_OBJECT,
                                    properties={
                                        'min': openapi.Schema(type=openapi.TYPE_INTEGER),
                                        'max': openapi.Schema(type=openapi.TYPE_INTEGER)
                                    }
                                ),
                                'sort_by': openapi.Schema(
                                    type=openapi.TYPE_ARRAY,
                                    description='Available sort options',
                                    items=openapi.Schema(
                                        type=openapi.TYPE_OBJECT,
                                        properties={
                                            'key': openapi.Schema(type=openapi.TYPE_STRING, example='low_to_high'),
                                            'value': openapi.Schema(type=openapi.TYPE_STRING, example='کم به زیاد')
                                        }
                                    )
                                )
                            }
                        ),
                        'sort_by': openapi.Schema(type=openapi.TYPE_STRING, description='Current sort order applied to results')
                    }
                )
            )
        },
    )
    def post(self, request, *args, **kwargs):
        serializer = TourHotelSearchRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data

        origin = payload["origin"]
        destination = payload["destination"]
        departure_date = payload["departure_date"]
        rooms = payload["rooms"]
        
        # Initialize session if not exists
        from tour.utils.booking_session import BookingSessionManager
        manager = BookingSessionManager(request)
        if not manager.get_search_params():
            manager.initialize_booking({
                'origin': origin,
                'destination': destination,
                'departure_date': departure_date,
                'rooms': rooms,
            })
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

        # Calculate total adults and children
        total_adults = sum(room["adults"] for room in rooms)
        total_children = sum(len(room["children"]) for room in rooms)
        total_rooms = len(rooms)

        # Filter tour packages by origin and destination
        packages = TourPackage.objects.select_related("agency").prefetch_related(
            "origin", "stops__destination"
        ).filter(
            origin__name__icontains=origin,
            stops__destination__name__icontains=destination
        ).distinct()

        # Filter departures by departure_date
        departures = Departure.objects.filter(
            flight_option__package__in=packages,
            departure_date_jalali=departure_date
        ).select_related("flight_option", "flight_option__package", "flight_option__package__agency").distinct()

        # Get hotel options for these departures
        # Get package IDs from departures
        package_ids = departures.values_list('flight_option__package_id', flat=True).distinct()
        hotel_options = HotelOption.objects.filter(
            stop__package_id__in=package_ids
        ).select_related(
            "hotel", "hotel__city", "stop__package__agency"
        ).prefetch_related(
            "hotel__images", "hotel__amenities", "hotel__tags", "hotel__external_reviews",
            "room_types__room_type"  # Prefetch room types for availability checking
        ).distinct()

        # Calculate filters based ONLY on origin, destination, departure_date, and room availability
        # This should be done BEFORE applying other filters (amenities, min_rating, price)
        # so filters remain static regardless of other filter selections
        
        # First, filter hotel options based on room availability
        # Only include hotels that have room types that can accommodate the requested room arrangement
        available_hotel_option_ids = []
        
        # Prefetch room types for all hotel options in one query
        # Get all hotel option room types with their room types prefetched
        hotel_option_ids_list = list(hotel_options.values_list('id', flat=True))
        room_types_by_hotel_option = {}
        
        if hotel_option_ids_list:
            # Get all room type options for these hotel options
            all_room_type_options = HotelOptionRoomType.objects.filter(
                hotel_option_id__in=hotel_option_ids_list
            ).select_related('room_type')
            
            # Group room type options by hotel_option_id
            for room_type_option in all_room_type_options:
                hotel_option_id = room_type_option.hotel_option_id
                if hotel_option_id not in room_types_by_hotel_option:
                    room_types_by_hotel_option[hotel_option_id] = []
                if room_type_option.room_type:
                    room_types_by_hotel_option[hotel_option_id].append(room_type_option.room_type)
        
        # Now check each hotel option (evaluate queryset once)
        hotel_options_list = list(hotel_options)
        for hotel_option in hotel_options_list:
            hotel_option_id = hotel_option.id
            
            # Get room types for this hotel option
            if hotel_option_id in room_types_by_hotel_option:
                available_room_types = room_types_by_hotel_option[hotel_option_id]
            else:
                # Fallback: try to get from prefetched data
                room_type_options = list(hotel_option.room_types.all())
                available_room_types = [
                    rt.room_type for rt in room_type_options 
                    if rt.room_type is not None
                ]
            
            if not available_room_types:
                continue
            
            # Check if we can accommodate all rooms in the request
            # For each room, check if there's at least one room type that can fit it
            all_rooms_match = True
            for room in rooms:
                room_adults = room["adults"]
                room_children = room.get("children", [])
                children_with_bed = [c for c in room_children if c.get("age", 0) >= 2]
                infants = [c for c in room_children if c.get("age", 0) < 2]
                
                # Check if any room type can accommodate this room
                room_matches = False
                for room_type in available_room_types:
                    # Ensure we have valid max values (handle None or 0)
                    max_adults = room_type.max_adults or 0
                    # Use sum of max_children_with_bed and max_children_without_bed for total children capacity
                    # Fallback to max_children if new fields are not set (backward compatibility)
                    max_children = (
                        (room_type.max_children_with_bed + room_type.max_children_without_bed)
                        if hasattr(room_type, 'max_children_with_bed') and hasattr(room_type, 'max_children_without_bed')
                        else (room_type.max_children or 0)
                    )
                    max_infants = room_type.max_infants or 0
                    
                    if (room_adults <= max_adults and 
                        len(children_with_bed) <= max_children and
                        len(infants) <= max_infants):
                        room_matches = True
                        break
                
                if not room_matches:
                    all_rooms_match = False
                    break
            
            # If all rooms can be matched, this hotel option is available
            if all_rooms_match:
                available_hotel_option_ids.append(hotel_option_id)
        
        # Store original hotel_options for filter calculation if needed
        original_hotel_options = hotel_options_list
        
        # Filter hotel options to only those with available room arrangements
        if available_hotel_option_ids:
            hotel_options = HotelOption.objects.filter(id__in=available_hotel_option_ids).select_related(
                "hotel", "hotel__city", "stop__package__agency"
            ).prefetch_related(
                "hotel__images", "hotel__amenities", "hotel__tags", "hotel__external_reviews",
                "room_types__room_type"
            ).distinct()
        else:
            # If no hotels match room requirements, use empty queryset
            hotel_options = HotelOption.objects.none()
        
        # Get all unique hotels from the filtered query (only hotels with available room options)
        if available_hotel_option_ids:
            initial_hotel_ids = list(hotel_options.values_list("hotel_id", flat=True).distinct())
            initial_hotels = Hotel.objects.filter(id__in=initial_hotel_ids).select_related("city").prefetch_related("amenities") if initial_hotel_ids else Hotel.objects.none()
        else:
            initial_hotel_ids = []
            initial_hotels = Hotel.objects.none()
        
        # Get unique providers (agencies) from packages that have available hotels
        initial_packages = packages.filter(id__in=package_ids).select_related('agency')
        # Only include providers that have hotels with available room options
        available_providers_list = []
        seen_agency_ids = set()
        for pkg in initial_packages:
            if pkg.agency and pkg.agency.id not in seen_agency_ids:
                # Check if this package has any hotel options with available rooms
                pkg_hotel_options = hotel_options.filter(stop__package_id=pkg.id)
                if pkg_hotel_options.exists():
                    seen_agency_ids.add(pkg.agency.id)
                    agency = pkg.agency
                    # Use slug as key, or generate from name if slug doesn't exist
                    agency_key = getattr(agency, 'slug', None) or slugify(agency.name)
                    available_providers_list.append({
                        "key": agency_key,
                        "value": agency.name
                    })
        
        # Sort by value (agency name)
        available_providers = sorted(available_providers_list, key=lambda x: x["value"])
        
        # Get unique agency services from tour packages that have available hotels
        # Only include services where show_in_hotel_search_api=True
        # Get package IDs that have available hotel options
        available_package_ids = set()
        if available_hotel_option_ids:
            available_package_ids = set(hotel_options.values_list('stop__package_id', flat=True).distinct())
        
        # Get agency services from these packages
        package_agency_services = TourPackageAgencyService.objects.filter(
            tour_package_id__in=available_package_ids,
            show_in_hotel_search_api=True
        ).select_related('agency_service').distinct()
        
        # Get unique agency services with their slugs
        available_agency_services_list = []
        seen_service_ids = set()
        for pas in package_agency_services:
            if pas.agency_service and pas.agency_service.id not in seen_service_ids:
                seen_service_ids.add(pas.agency_service.id)
                service = pas.agency_service
                # Ensure slug exists - if not, generate it and save
                service_slug = getattr(service, 'slug', None)
                if not service_slug:
                    # Generate slug and save the service
                    service_slug = slugify(service.name)
                    base_slug = service_slug
                    idx = 1
                    while AgencyService.objects.filter(slug=service_slug).exclude(pk=service.pk).exists():
                        service_slug = f"{base_slug}-{idx}"
                        idx += 1
                    service.slug = service_slug
                    service.save(update_fields=['slug'])
                
                available_agency_services_list.append({
                    "key": service_slug,
                    "value": service.name
                })
        
        # Sort by value (service name)
        available_agency_services = sorted(available_agency_services_list, key=lambda x: x["value"])
        
        # Get durations from initial packages that have available hotels
        available_durations_set = set()
        for pkg in initial_packages:
            if pkg.total_nights:
                # Check if this package has any hotel options with available rooms
                pkg_hotel_options = hotel_options.filter(stop__package_id=pkg.id)
                if pkg_hotel_options.exists():
                    available_durations_set.add(pkg.total_nights)
        
        available_durations = sorted(available_durations_set)
        formatted_durations = [
            {
                "key": str(duration),
                "value": f"{duration} شب"
            }
            for duration in available_durations
        ]
        
        # Get price range from initial hotel options (before other filters)
        # Get all room type prices for initial hotel options
        initial_hotel_option_ids = hotel_options.values_list("id", flat=True).distinct()
        initial_prices = HotelOptionRoomType.objects.filter(
            hotel_option_id__in=initial_hotel_option_ids
        ).values_list("base_price_irr", flat=True)
        
        price_range = {}
        if initial_prices:
            price_range = {
                "min": min(initial_prices),
                "max": max(initial_prices)
            }
        
        # Get unique meal plans from hotel options that have available rooms
        available_meal_plans_set = set()
        if available_hotel_option_ids:
            # Use the filtered hotel options
            for hotel_option in hotel_options:
                if hotel_option.meal_service:
                    available_meal_plans_set.add(hotel_option.meal_service)
        
        available_meal_plans = sorted([
            {
                "key": meal_code,
                "value": MEAL_PLAN_PERSIAN.get(meal_code, meal_code)
            }
            for meal_code in available_meal_plans_set
        ], key=lambda x: x["value"])
        
        # Available sort options
        available_sort_options = [
            {
                "key": "low_to_high",
                "value": "کم به زیاد"
            },
            {
                "key": "high_to_low",
                "value": "زیاد به کم"
            },
            {
                "key": "popularrating",
                "value": "محبوب‌ترین"
            }
        ]
        
        # Store filters data for later use
        filters_data = {
            "providers": available_providers,
            "agency_services": available_agency_services,  # Agency services in filters
            "durations": formatted_durations,
            "meal_plans": available_meal_plans,
            "price_range": price_range,
            "sort_by": available_sort_options  # Available sort options
        }

        # Now apply other filters (amenities/agency_services, min_rating) - these affect results but NOT the filters data
        # Filter by minimum rating
        if min_rating > 0:
            hotel_options = hotel_options.filter(hotel__stars__gte=min_rating)

        # Filter by agency_services if provided
        # agency_services is a list of service slugs/keys (e.g., ['official-tour-guide', 'airport-transfer'])
        # UNION logic: Returns hotels that have ANY of the selected services (OR, not AND)
        if agency_services:
            # Filter by agency services - agency_services is a list of service slugs/keys
            # Build OR conditions for UNION logic (any selected service matches)
            amenity_filters = Q()
            for service_key in agency_services:
                if service_key:  # Only process non-empty keys
                    # Find agency services that match this slug/key
                    # Try to match by slug first (if slug field exists), then by slugified name, then by name
                    matching_services = AgencyService.objects.none()
                    
                    # Check if slug field exists on the model
                    if hasattr(AgencyService, 'slug'):
                        matching_services = AgencyService.objects.filter(
                            slug=service_key
                        )
                        
                        # If no match by slug, try matching by slugified name
                        if not matching_services.exists():
                            matching_services = AgencyService.objects.filter(
                                slug=slugify(service_key)
                            )
                    
                    # If still no match, try matching by name (for backward compatibility)
                    if not matching_services.exists():
                        service_name_from_key = service_key.replace('_', ' ').replace('-', ' ')
                        matching_services = AgencyService.objects.filter(
                            name__iexact=service_name_from_key
                        )
                        
                        # If no exact match, try case-insensitive contains
                        if not matching_services.exists():
                            matching_services = AgencyService.objects.filter(
                                name__icontains=service_name_from_key
                            )
                    
                    if matching_services.exists():
                        # Filter hotel options by packages that have these agency services with show_in_hotel_search_api=True
                        # Use |= (OR) to combine multiple services - UNION logic
                        service_ids = list(matching_services.values_list('id', flat=True))
                        amenity_filters |= Q(
                            stop__package__package_agency_services__agency_service_id__in=service_ids,
                            stop__package__package_agency_services__show_in_hotel_search_api=True
                        )
            
            if amenity_filters:
                hotel_options = hotel_options.filter(amenity_filters).distinct()
        
        # Filter by providers if provided
        # providers is a list of agency slugs/keys
        # UNION logic: Returns hotels from ANY of the selected providers (OR, not AND)
        if providers:
            # Try to match by slug first, then by name
            # Build OR conditions for UNION logic (any selected provider matches)
            provider_filters = Q()
            for provider_key in providers:
                if provider_key:
                    # Check if slug field exists on Agency model
                    if hasattr(Agency, 'slug'):
                        # Try matching by slug
                        matching_agencies = Agency.objects.filter(slug=provider_key)
                        if not matching_agencies.exists():
                            # Try matching by slugified key
                            matching_agencies = Agency.objects.filter(slug=slugify(provider_key))
                    else:
                        matching_agencies = Agency.objects.none()
                    
                    # If no match by slug, try by name (for backward compatibility)
                    if not matching_agencies.exists():
                        matching_agencies = Agency.objects.filter(name__iexact=provider_key)
                        if not matching_agencies.exists():
                            matching_agencies = Agency.objects.filter(name__icontains=provider_key)
                    
                    if matching_agencies.exists():
                        agency_ids = list(matching_agencies.values_list('id', flat=True))
                        # Use |= (OR) to combine multiple providers - UNION logic
                        provider_filters |= Q(stop__package__agency_id__in=agency_ids)
            
            if provider_filters:
                hotel_options = hotel_options.filter(provider_filters).distinct()
        
        # Filter by durations if provided
        # UNION logic: Returns hotels with ANY of the selected durations (OR, not AND)
        # Example: durations ["2", "4"] returns hotels with 2 nights OR 4 nights
        if durations:
            # Convert duration keys to integers for filtering
            duration_values = []
            for duration_key in durations:
                try:
                    duration_values.append(int(duration_key))
                except (ValueError, TypeError):
                    continue
            if duration_values:
                # Use __in for UNION logic - matches any of the selected durations
                hotel_options = hotel_options.filter(
                    stop__package__total_nights__in=duration_values
                ).distinct()
        
        # Filter by meal plans if provided
        # UNION logic: Returns hotels with ANY of the selected meal plans (OR, not AND)
        # Example: meal_plans ["BB", "HB"] returns hotels with BB OR HB meal plans
        if meal_plans:
            # Use __in for UNION logic - matches any of the selected meal plans
            hotel_options = hotel_options.filter(
                meal_service__in=meal_plans
            ).distinct()

        # Get unique (hotel, package) combinations
        # Group hotel options by hotel and package
        hotel_package_combinations = hotel_options.values('hotel_id', 'stop__package_id').distinct()
        
        # Get all unique hotels for prefetching
        hotel_ids = hotel_options.values_list("hotel_id", flat=True).distinct()
        hotels_dict = {
            hotel.id: hotel 
            for hotel in Hotel.objects.filter(id__in=hotel_ids).select_related(
                "city"
            ).prefetch_related(
                "images", "amenities", "tags", "external_reviews"
            )
        }

        # Build results with pricing - one result per (hotel, package) combination
        results = []
        for combo in hotel_package_combinations:
            hotel_id = combo['hotel_id']
            package_id = combo['stop__package_id']
            
            if not hotel_id or not package_id:
                continue
                
            hotel = hotels_dict.get(hotel_id)
            if not hotel:
                continue
            
            # Get hotel options for this specific hotel and package combination
            hotel_opts = hotel_options.filter(
                hotel_id=hotel_id,
                stop__package_id=package_id
            ).prefetch_related('room_types__room_type', 'stop__package', 'stop__package__agency')
            
            if not hotel_opts.exists():
                continue

            # Verify that this hotel has room types that can accommodate the requested room arrangement
            # This is a double-check since we already filtered earlier, but ensures consistency
            has_available_rooms = False
            for hotel_option in hotel_opts:
                room_type_options = hotel_option.room_types.all()
                if not room_type_options.exists():
                    continue
                
                # Extract room types with their capacity info
                available_room_types = []
                for room_type_option in room_type_options:
                    room_type = room_type_option.room_type
                    if room_type:
                        available_room_types.append(room_type)
                
                if not available_room_types:
                    continue
                
                # Check if we can accommodate all rooms
                all_rooms_match = True
                for room in rooms:
                    room_adults = room["adults"]
                    room_children = room["children"]
                    children_with_bed = [c for c in room_children if c["age"] >= 2]
                    infants = [c for c in room_children if c["age"] < 2]
                    
                    # Check if any room type can accommodate this room
                    room_matches = False
                    for room_type in available_room_types:
                        if (room_adults <= room_type.max_adults and 
                            len(children_with_bed) <= room_type.max_children and
                            len(infants) <= room_type.max_infants):
                            room_matches = True
                            break
                    
                    if not room_matches:
                        all_rooms_match = False
                        break
                
                if all_rooms_match:
                    has_available_rooms = True
                    break
            
            if not has_available_rooms:
                continue

            # Find the best price (minimum base_price_irr) from all room types for this hotel-package combination
            best_room_type_price = HotelOptionRoomType.objects.filter(
                hotel_option__in=hotel_opts
            ).order_by('base_price_irr').first()
            
            if not best_room_type_price:
                continue
                
            # Get the hotel option that contains this room type (for child/infant pricing)
            best_option = best_room_type_price.hotel_option
            
            # Calculate price (will be recalculated with correct nights later)
            base_price_per_night = best_room_type_price.base_price_irr
            total_price = base_price_per_night * total_rooms  # Initial price, will be updated with nights

            # Get hotel images
            images = hotel.images.all()[:5]
            image_urls = []
            primary_image_url = None
            for img in images:
                try:
                    if img.optimized_image:
                        url = request.build_absolute_uri(img.optimized_image.url)
                    elif img.image:
                        url = request.build_absolute_uri(img.image.url)
                    else:
                        continue
                    image_urls.append(url)
                    if img.is_primary:
                        primary_image_url = url
                except Exception:
                    continue

            # Get external ratings
            reviews = hotel.external_reviews.filter(is_active=True)
            reviews_data = []
            total_review_count = 0
            for review in reviews:
                reviews_data.append({
                    "site_name": review.site_name,
                    "rating": float(review.rating),
                    "review_count": review.review_count
                })
                total_review_count += review.review_count

            avg_rating = None
            if reviews.exists():
                avg_rating = float(sum(r.rating for r in reviews) / reviews.count())

            external_ratings = {
                "average_rating": round(avg_rating, 1) if avg_rating else None,
                "total_sites": reviews.count(),
                "total_review_count": total_review_count,
                "reviews": reviews_data
            }

            # Get tags
            tag_names = list(hotel.tags.values_list("name", flat=True))

            # Get SEO
            seo = {
                "title": hotel.seo_title or f"هتل {hotel.name}",
                "description": hotel.seo_description or f"هتل {hotel.name}",
                "keywords": hotel.seo_keywords or [f"هتل {hotel.name}"]
            }

            # Get provider (agency) for this specific package
            try:
                package = TourPackage.objects.select_related('agency').get(id=package_id)
                provider_name = package.agency.name if package.agency else ""
                providers = [provider_name] if provider_name else []
            except TourPackage.DoesNotExist:
                providers = []
                package = None
            
            # Get agency services for this specific package
            # Only include services where show_in_hotel_search_api=True (from the intermediate model)
            package_agency_services = TourPackageAgencyService.objects.filter(
                tour_package_id=package_id,
                show_in_hotel_search_api=True
            ).select_related('agency_service')
            
            # Build the services list for this package
            agency_services_list = []
            for package_service in package_agency_services:
                service = package_service.agency_service
                agency_services_list.append({
                    "name": service.name
                })

            # Calculate nights from the matching departure
            time_range_result = None
            hotel_nights = 1  # Default nights
            if package:
                # Get the departure matching the departure_date for this package
                matching_dep = Departure.objects.filter(
                    flight_option__package=package,
                    departure_date_jalali=departure_date
                ).first()
                
                if matching_dep and matching_dep.return_date_jalali:
                    # Calculate nights from matching departure
                    try:
                        dep_parts = matching_dep.departure_date_jalali.split('-')
                        ret_parts = matching_dep.return_date_jalali.split('-')
                        if len(dep_parts) == 3 and len(ret_parts) == 3:
                            dep_jalali = jdatetime.date(int(dep_parts[0]), int(dep_parts[1]), int(dep_parts[2]))
                            ret_jalali = jdatetime.date(int(ret_parts[0]), int(ret_parts[1]), int(ret_parts[2]))
                            hotel_nights = (ret_jalali - dep_jalali).days
                            
                            # Format dates for display
                            dep_day = dep_jalali.day
                            dep_month_name = PERSIAN_MONTH_NAMES.get(dep_jalali.month, '')
                            departure_formatted = f"{dep_day} {dep_month_name}"
                            
                            ret_day = ret_jalali.day
                            ret_month_name = PERSIAN_MONTH_NAMES.get(ret_jalali.month, '')
                            end_date_formatted = f"{ret_day} {ret_month_name}"
                            
                            time_range_result = {
                                "departure_date": departure_formatted,
                                "end_date": end_date_formatted,
                                "duration": hotel_nights
                            }
                    except (ValueError, IndexError):
                        pass
                
                # Recalculate total price with correct nights
                total_price = base_price_per_night * hotel_nights * total_rooms
                for room in rooms:
                    children_with_bed = len([c for c in room["children"] if c["age"] >= 2])
                    total_price += (children_with_bed * best_option.child_with_bed_irr * hotel_nights)
            
            # Ensure time_range_result always has duration, even if dates are missing
            if time_range_result is None:
                time_range_result = {
                    "duration": hotel_nights
                }
            elif "duration" not in time_range_result:
                time_range_result["duration"] = hotel_nights

            # Get the first hotel_option for this combination to use as the ID
            # This ID will be used to query room types for this specific hotel-package combination
            first_hotel_option = hotel_opts.first()
            hotel_option_id = first_hotel_option.id if first_hotel_option else None
            
            if not hotel_option_id:
                continue
            
            # Get meal plan from the hotel option and translate to Persian
            meal_plan = None
            if first_hotel_option:
                meal_service_code = first_hotel_option.meal_service  # Returns the key like 'BB', 'HB', etc.
                meal_plan = MEAL_PLAN_PERSIAN.get(meal_service_code, meal_service_code)  # Translate to Persian
            
            # Build result
            result = {
                "id": hotel_option_id,  # Return hotel_option.id instead of hotel.id
                "name": hotel.name,
                "city": hotel.city.name if hotel.city else "",
                "stars": hotel.stars,
                "primary_image": primary_image_url,
                "images": image_urls,
                "external_ratings": external_ratings,
                "tags": tag_names,
                "seo": seo,
                "sponsored": False,  # Can be enhanced later
                "refundable": True,  # Can be enhanced later
                "lat": str(hotel.latitude) if hotel.latitude else None,
                "lng": str(hotel.longitude) if hotel.longitude else None,
                "currency": hotel.currency or "تومان",
                "price_per_night": base_price_per_night,
                "total_price": {
                    "base_price": total_price,
                    "price_per_night": base_price_per_night,
                    "nights": hotel_nights,
                    "rooms": total_rooms,
                    "adults": total_adults,
                    "children": total_children,
                    "currency": hotel.currency or "تومان"
                },
                "providers": providers,
                "time_range": time_range_result,
                "agency_services": agency_services_list,
                "meal_plan": meal_plan,
                "_avg_rating": avg_rating  # Store for sorting (not returned in response)
            }
            
            # Filter by price range
            if min_price is not None and base_price_per_night < min_price:
                continue
            if max_price is not None and base_price_per_night > max_price:
                continue
            
            results.append(result)

        # Sort results
        if sort_by == "popularrating":
            # Sort by average review rating (highest first), hotels without reviews go to the end
            results.sort(key=lambda x: x["_avg_rating"] if x["_avg_rating"] is not None else -1, reverse=True)
        elif sort_by == "low_to_high":
            results.sort(key=lambda x: x["price_per_night"])
        else:  # high_to_low
            results.sort(key=lambda x: x["price_per_night"], reverse=True)
        
        # Remove the temporary sorting field before returning
        for result in results:
            result.pop("_avg_rating", None)

        # Pagination
        paginator = Paginator(results, 20)  # 20 items per page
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

        # Filters data was already calculated earlier based on origin, destination, and departure_date only
        # It does not change based on other filters (amenities, min_rating, price)

        return Response({
            "results": page_obj.object_list,
            "pagination": pagination_data,
            "filters": filters_data,
            "sort_by": sort_by
        }, status=status.HTTP_200_OK)


class HotelRoomsView(APIView):
    """
    Fetch room options for hotels based on hotel IDs.
    Returns room options with pricing and arrangements.
    """

    @swagger_auto_schema(
        operation_summary="Fetch room options for hotels",
        request_body=HotelRoomsRequestSerializer,
        responses={200: HotelRoomsResponseSerializer},
    )
    def post(self, request, *args, **kwargs):
        serializer = HotelRoomsRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data

        hotel_ids = payload["hotel_ids"]
        rooms = payload["rooms"]

        # Default nights (will be calculated per hotel option if departure info is available)
        nights = 1

        # Calculate total adults and children from rooms
        total_adults = sum(room["adults"] for room in rooms)
        total_children_with_bed = sum(
            len([c for c in room["children"] if c["age"] >= 2]) for room in rooms
        )
        total_infants = sum(
            len([c for c in room["children"] if c["age"] < 2]) for room in rooms
        )

        # Get hotel options - hotel_ids are now actually hotel_option_ids from the search API
        # Filter directly by hotel_option IDs
        hotel_options = HotelOption.objects.filter(
            id__in=hotel_ids
        ).select_related(
            "hotel", "stop", "stop__package"
        ).prefetch_related(
            "room_types__room_type"
        ).distinct()
        
        # Get package IDs from the hotel options
        package_ids = hotel_options.values_list('stop__package_id', flat=True).distinct()
        
        # Get all packages for hotel options
        hotel_packages = set()
        for option in hotel_options:
            if option.stop and option.stop.package:
                hotel_packages.add(option.stop.package)
        
        # Try to get a departure from any of the packages to calculate nights
        # Use the first available departure
        matching_dep = Departure.objects.filter(
            flight_option__package__in=hotel_packages
        ).order_by('departure_date_jalali').first()
        
        if matching_dep and matching_dep.return_date_jalali:
            # Calculate nights from matching departure
            try:
                dep_parts = matching_dep.departure_date_jalali.split('-')
                ret_parts = matching_dep.return_date_jalali.split('-')
                if len(dep_parts) == 3 and len(ret_parts) == 3:
                    dep_jalali = jdatetime.date(int(dep_parts[0]), int(dep_parts[1]), int(dep_parts[2]))
                    ret_jalali = jdatetime.date(int(ret_parts[0]), int(ret_parts[1]), int(ret_parts[2]))
                    nights = (ret_jalali - dep_jalali).days
            except (ValueError, IndexError):
                nights = 1

        # Build room options for each hotel option and room type
        room_options = []
        seen_combinations = set()  # To avoid duplicates

        # Get all hotel option room types with their hotel options
        hotel_option_room_types = HotelOptionRoomType.objects.filter(
            hotel_option__in=hotel_options
        ).select_related('hotel_option', 'room_type')

        for hotel_option_room_type in hotel_option_room_types:
            option = hotel_option_room_type.hotel_option
            room_type = hotel_option_room_type.room_type
            base_price_per_night = hotel_option_room_type.base_price_irr

            # Calculate arrangement for each room in the request
            for room_idx, room in enumerate(rooms):
                room_adults = room["adults"]
                room_children = room["children"]
                
                # Separate children by age
                children_with_bed = [c for c in room_children if c["age"] >= 2]
                infants = [c for c in room_children if c["age"] < 2]

                # Check if this arrangement fits the room type
                # Use sum of max_children_with_bed and max_children_without_bed for total children capacity
                # Fallback to max_children if new fields are not set (backward compatibility)
                max_children_total = (
                    (room_type.max_children_with_bed + room_type.max_children_without_bed)
                    if hasattr(room_type, 'max_children_with_bed') and hasattr(room_type, 'max_children_without_bed')
                    else (room_type.max_children or 0)
                )
                if (room_adults > room_type.max_adults or 
                    len(children_with_bed) > max_children_total or
                    len(infants) > room_type.max_infants):
                            continue

                # Create a unique key for this combination (include room type)
                combo_key = (option.id, hotel_option_room_type.room_type.id, room_adults, len(children_with_bed), len(infants))
                if combo_key in seen_combinations:
                    continue
                seen_combinations.add(combo_key)

                # Calculate total price
                total_price = base_price_per_night * nights
                
                # Add children with bed pricing
                total_price += len(children_with_bed) * option.child_with_bed_irr * nights
                
                # Add infant pricing (if any)
                total_price += len(infants) * option.infant_irr * nights

                # Build arrangement message in Persian for this room option
                message_parts = []
                if room_adults > 0:
                    if room_adults == 1:
                        message_parts.append("یک بزرگسال")
                    else:
                        message_parts.append(f"{room_adults} بزرگسال")
                
                if len(children_with_bed) > 0:
                    if len(children_with_bed) == 1:
                        message_parts.append("یک کودک با تخت")
                    else:
                        message_parts.append(f"{len(children_with_bed)} کودک با تخت")
                
                if len(infants) > 0:
                    if len(infants) == 1:
                        message_parts.append("یک نوزاد")
                    else:
                        message_parts.append(f"{len(infants)} نوزاد")

                arrangement_message = " و ".join(message_parts) if message_parts else ""

                # Get package, departure, and stop information for this room option
                package_id = None
                departure_id = None
                stop_id = None
                if option.stop:
                    stop_id = option.stop.id
                    if option.stop.package:
                        package_id = option.stop.package.id
                        # Get the first available departure for this package
                        matching_departure = Departure.objects.filter(
                            flight_option__package=option.stop.package
                        ).order_by('departure_date_jalali').first()
                        if matching_departure:
                            departure_id = matching_departure.id

                # Build room option (no arrangement payload returned)
                room_option = {
                    "hotel_option_id": option.id,  # Actual hotel option ID from search results
                    "hotel_option_room_type_id": hotel_option_room_type.id,  # Room type within the hotel option
                    "package_id": package_id,
                    "departure_id": departure_id,
                    "room_type": {
                        "name": room_type.name,
                        "capacity": room_type.capacity,
                        "bed_configuration": room_type.bed_configuration,
                        "room_amenities": room_type.room_amenities or {}
                    },
                    "total_price": total_price,
                    "message": arrangement_message
                }
                room_options.append(room_option)

        return Response({
            "room_options": room_options
        }, status=status.HTTP_200_OK)


class RoomSelectionSaveView(APIView):
    """
    Save room selection to session.
    Called when user selects a room from the modal.
    """
    
    @swagger_auto_schema(
        operation_summary="Save room selection to session",
        operation_description="Saves hotel + room selection to session. Hotel and room are selected together on the same page.",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['hotel_option_id', 'hotel_option_room_type_id', 'package_id', 'departure_id', 'rooms'],
            properties={
                'hotel_option_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Hotel option ID from search results'),
                'hotel_option_room_type_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Hotel option room type ID from room options API'),
                'package_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Package ID'),
                'departure_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Departure ID'),
                'hotel_name': openapi.Schema(type=openapi.TYPE_STRING, description='Hotel name (for reference)'),
                'hotel_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Hotel ID (for reference)'),
                'room_type': openapi.Schema(type=openapi.TYPE_OBJECT, description='Room type details'),
                'rooms': openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    items=openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        properties={
                            'adults': openapi.Schema(type=openapi.TYPE_INTEGER),
                            'children': openapi.Schema(
                                type=openapi.TYPE_ARRAY,
                                items=openapi.Schema(
                                    type=openapi.TYPE_OBJECT,
                                    properties={
                                        'age': openapi.Schema(type=openapi.TYPE_INTEGER)
                                    }
                                )
                            ),
                        }
                    ),
                    description='Room configuration (adults, children)'
                ),
                'total_price': openapi.Schema(type=openapi.TYPE_INTEGER, description='Total price'),
            }
        ),
        responses={200: openapi.Response(
            description="Room selection saved",
            schema=openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'message': openapi.Schema(type=openapi.TYPE_STRING),
                    'step': openapi.Schema(type=openapi.TYPE_STRING),
                }
            )
        )}
    )
    def post(self, request, *args, **kwargs):
        from tour.utils.booking_session import BookingSessionManager
        
        manager = BookingSessionManager(request)
        
        # Validate search params exist
        if not manager.get_search_params():
            return Response(
                {'error': 'Please search for hotels first'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Save room selection (includes hotel + room data)
        room_data = {
            'hotel_option_id': request.data.get('hotel_option_id'),
            'hotel_option_room_type_id': request.data.get('hotel_option_room_type_id'),
            'package_id': request.data.get('package_id'),
            'departure_id': request.data.get('departure_id'),
            'hotel_name': request.data.get('hotel_name'),
            'hotel_id': request.data.get('hotel_id'),
            'room_type': request.data.get('room_type', {}),
            'rooms': request.data.get('rooms', []),
            'total_price': request.data.get('total_price'),
        }
        
        manager.set_room_selection(room_data)
        
        return Response({
            'message': 'Room selection saved',
            'step': manager.get_current_step()
        }, status=status.HTTP_200_OK)


class TourFlightOptionsView(APIView):
    """
    Fetch flight options for a tour package based on package_id, hotel_option_id, and departure_id.
    Returns ALL flight options for ALL stops in the tour package along with hotel and package information.
    Flight options are sold as part of the whole package, not separately per stop.
    """

    @swagger_auto_schema(
        operation_summary="Get flight options for a tour package",
        operation_description="Returns ALL flight options for ALL stops in the tour package along with selected hotel details, total price, and complete tour package information.",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['package_id', 'hotel_option_id', 'hotel_option_room_type_id', 'departure_id'],
            properties={
                'package_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Tour package ID'),
                'hotel_option_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Hotel option ID (from hotel search API)'),
                'hotel_option_room_type_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Hotel option room type ID (from room options API)'),
                'departure_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Departure ID'),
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
                                items=openapi.Schema(
                                    type=openapi.TYPE_OBJECT,
                                    properties={
                                        'route_id': openapi.Schema(type=openapi.TYPE_INTEGER),
                                        'flight_number': openapi.Schema(type=openapi.TYPE_STRING, nullable=True),
                                        'airline_name': openapi.Schema(type=openapi.TYPE_STRING, nullable=True),
                                        'airline_code': openapi.Schema(type=openapi.TYPE_STRING, nullable=True),
                                        'origin': openapi.Schema(type=openapi.TYPE_STRING, nullable=True),
                                        'destination': openapi.Schema(type=openapi.TYPE_STRING, nullable=True),
                                        'departure_time': openapi.Schema(type=openapi.TYPE_STRING, nullable=True, description='Departure time in HH:MM format'),
                                        'duration_minutes': openapi.Schema(type=openapi.TYPE_INTEGER, nullable=True),
                                    }
                                )
                            ),
                        }
                    )
                ),
                'package_id': openapi.Schema(type=openapi.TYPE_INTEGER),
                'package_title': openapi.Schema(type=openapi.TYPE_STRING),
            }
        )}
    )
    def post(self, request, *args, **kwargs):
        package_id = request.data.get('package_id')
        hotel_option_id = request.data.get('hotel_option_id')
        hotel_option_room_type_id = request.data.get('hotel_option_room_type_id')
        departure_id = request.data.get('departure_id')

        if not package_id or not hotel_option_id or not hotel_option_room_type_id or not departure_id:
            return Response(
                {'error': 'package_id, hotel_option_id, hotel_option_room_type_id, and departure_id are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Save flight selection to session after user selects flights
        from tour.utils.booking_session import BookingSessionManager
        manager = BookingSessionManager(request)
        
        # Validate room is selected first
        if not manager.get_room_selection():
            return Response(
                {'error': 'Please select a room first'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Get the tour package with agency and prefetch agency services
            package = TourPackage.objects.select_related('agency').prefetch_related('agency_services').get(id=package_id)
            
            # Get the departure (verify it belongs to a flight option in this package)
            departure = Departure.objects.get(
                id=departure_id, 
                flight_option__package=package
            )
            
            # Get the hotel option
            hotel_option = HotelOption.objects.select_related(
                'hotel', 'hotel__city', 'stop'
            ).get(id=hotel_option_id)
            
            # Verify hotel option belongs to this package
            if hotel_option.stop.package_id != package_id:
                return Response(
                    {'error': f'Hotel option {hotel_option_id} does not belong to package {package_id}'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Get the hotel option room type
            hotel_option_room_type = HotelOptionRoomType.objects.select_related(
                'hotel_option', 'room_type'
            ).get(id=hotel_option_room_type_id, hotel_option=hotel_option)
            
            # Get ALL stops for this package
            stops = TourPackageStop.objects.filter(package=package).order_by('stop_order')
            
            # Get ALL flight options for this package
            flight_options = FlightOption.objects.filter(
                package=package
            ).prefetch_related('routes', 'routes__company', 'routes__origin', 'routes__destination').order_by('-created_at')
            
            # Calculate total price: hotel price only (flight options no longer have prices)
            # First, get the hotel price from the room option (we need to calculate based on nights)
            # Calculate nights from departure dates
            nights = 1
            try:
                if departure.departure_date_jalali and departure.return_date_jalali:
                    dep_parts = departure.departure_date_jalali.split('-')
                    ret_parts = departure.return_date_jalali.split('-')
                    if len(dep_parts) == 3 and len(ret_parts) == 3:
                        dep_jalali = jdatetime.date(int(dep_parts[0]), int(dep_parts[1]), int(dep_parts[2]))
                        ret_jalali = jdatetime.date(int(ret_parts[0]), int(ret_parts[1]), int(ret_parts[2]))
                        nights = (ret_jalali - dep_jalali).days
            except (ValueError, IndexError):
                nights = 1
            
            # We already have the hotel_option_room_type from the hotel_option_id parameter
            # Calculate hotel total price (base price per night * nights)
            # Note: This is a simplified calculation. In reality, you might need to get the actual room selection details
            hotel_total_price = hotel_option_room_type.base_price_irr * nights
            
            # Flight options no longer have prices
            flight_total_price = 0
            
            # Total price
            total_price = hotel_total_price

            # Build flight options response
            flight_options_data = []
            for flight_option in flight_options:
                # Get all routes for this flight option
                routes_data = []
                for route in flight_option.routes.all():
                    # Format departure_time as HH:MM (remove seconds)
                    departure_time_str = None
                    if route.departure_time:
                        departure_time_str = route.departure_time.strftime('%H:%M')
                    
                    route_data = {
                        'route_id': route.id,
                        'flight_number': route.route_number or "",
                        'airline_name': route.company.name if route.company else "",
                        'airline_code': route.company.code if route.company else "",
                        'origin': route.origin.name if route.origin else "",
                        'destination': route.destination.name if route.destination else "",
                        'departure_time': departure_time_str,
                        'duration_minutes': route.duration_minutes or 0,
                    }
                    routes_data.append(route_data)
                
                flight_data = {
                    'id': flight_option.id,
                    'routes': routes_data
                }
                flight_options_data.append(flight_data)

            # Build hotel information
            room_type = hotel_option_room_type.room_type
            hotel_info = {
                'hotel_name': hotel_option.hotel.name,
                'hotel_city': hotel_option.hotel.city.name if hotel_option.hotel.city else "",
                'room_type_name': room_type.name if room_type else "",
                'hotel_price': hotel_total_price
            }
            
            # Get agency services for this package
            agency_services_list = [
                {'name': service.name}
                for service in package.agency_services.all()
            ]
            
            # Build tour package information
            package_info = {
                'id': package.id,
                'title': package.title,
                'total_nights': package.total_nights,
                'cancelation_policy': package.cancelation_policy,
                'required_documents': package.required_documents,
                'agency_Services': agency_services_list,
                'extra_information': package.extra_information,
                'agency': {
                    'id': package.agency.id,
                    'name': package.agency.name
                }
            }
            
            response_data = {
                'flight_options': flight_options_data,  # All flight options for all stops
                'hotel': hotel_info,
                'package': package_info,
                'departure': {
                    'id': departure.id,
                    'departure_date_jalali': departure.departure_date_jalali,
                    'return_date_jalali': departure.return_date_jalali,
                },
                'pricing': {
                    'total_price': total_price,
                    'currency': 'تومان'
                }
            }
            
            return Response(response_data, status=status.HTTP_200_OK)

        except TourPackage.DoesNotExist:
            return Response(
                {'error': f'Tour package with id {package_id} not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Departure.DoesNotExist:
            return Response(
                {'error': f'Departure with id {departure_id} not found for this package'},
                status=status.HTTP_404_NOT_FOUND
            )
        except HotelOption.DoesNotExist:
            return Response(
                {'error': f'Hotel option with id {hotel_option_id} not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        except HotelOptionRoomType.DoesNotExist:
            return Response(
                {'error': f'Hotel option room type with id {hotel_option_room_type_id} not found or does not belong to hotel option {hotel_option_id}'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {'error': f'Server error: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class BookingSessionSummaryView(APIView):
    """
    Get current booking session summary.
    Returns all booking data stored in session.
    """
    
    @swagger_auto_schema(
        operation_summary="Get booking session summary",
        operation_description="Returns current booking state from session including search params, selections, and passenger info.",
        responses={200: openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'step': openapi.Schema(type=openapi.TYPE_STRING),
                'search_params': openapi.Schema(type=openapi.TYPE_OBJECT),
                'hotel': openapi.Schema(type=openapi.TYPE_OBJECT, nullable=True),
                'room': openapi.Schema(type=openapi.TYPE_OBJECT, nullable=True),
                'flight': openapi.Schema(type=openapi.TYPE_OBJECT, nullable=True),
                'passenger': openapi.Schema(type=openapi.TYPE_OBJECT, nullable=True),
                'is_complete': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                'missing_steps': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_STRING)),
                'passenger_page_expired': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                'remaining_time': openapi.Schema(type=openapi.TYPE_INTEGER, nullable=True),
            }
        )}
    )
    def get(self, request):
        from tour.utils.booking_session import BookingSessionManager
        
        manager = BookingSessionManager(request)
        summary = manager.get_booking_summary()
        
        return Response(summary, status=status.HTTP_200_OK)


class FlightSelectionSaveView(APIView):
    """
    Save flight selection to session.
    Called when user selects flights.
    """
    
    @swagger_auto_schema(
        operation_summary="Save flight selection to session",
        operation_description="Saves selected flight options to session.",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['flight_option_ids'],
            properties={
                'flight_option_ids': openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    items=openapi.Schema(type=openapi.TYPE_INTEGER),
                    description='List of selected flight option IDs'
                ),
                'package_id': openapi.Schema(type=openapi.TYPE_INTEGER),
                'departure_id': openapi.Schema(type=openapi.TYPE_INTEGER),
            }
        ),
        responses={200: openapi.Response(description="Flight selection saved")}
    )
    def post(self, request):
        from tour.utils.booking_session import BookingSessionManager
        
        manager = BookingSessionManager(request)
        
        # Validate room is selected first
        if not manager.get_room_selection():
            return Response(
                {'error': 'Please select a room first'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        flight_data = {
            'flight_option_ids': request.data.get('flight_option_ids', []),
            'package_id': request.data.get('package_id'),
            'departure_id': request.data.get('departure_id'),
        }
        
        manager.set_flight_selection(flight_data)
        
        return Response({
            'message': 'Flight selection saved',
            'step': manager.get_current_step()
        }, status=status.HTTP_200_OK)


class PassengerInfoSaveView(APIView):
    """
    Save passenger information to session.
    Called when user enters passenger details.
    """
    
    @swagger_auto_schema(
        operation_summary="Save passenger information to session",
        operation_description="Saves passenger information to session. This is sensitive data stored only in session, never in URL.",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['passengers'],
            properties={
                'passengers': openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    items=openapi.Schema(type=openapi.TYPE_OBJECT),
                    description='List of passenger information'
                ),
            }
        ),
        responses={200: openapi.Response(description="Passenger info saved")}
    )
    def post(self, request):
        from tour.utils.booking_session import BookingSessionManager
        
        manager = BookingSessionManager(request)
        
        passenger_data = {
            'passengers': request.data.get('passengers', []),
        }
        
        manager.set_passenger_info(passenger_data)
        
        return Response({
            'message': 'Passenger information saved',
            'step': manager.get_current_step()
        }, status=status.HTTP_200_OK)
