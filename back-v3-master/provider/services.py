from accommodations.models import HotelChain, Hotel
from .models import ProviderHotelOffering
from locations.models import City
from rest_framework import serializers, status
from .selectors import get_hotel_room_types_queryset, get_hotel_search_queryset, find_nearest_available_dates
from .serializers import (
    HotelRoomTypeSerializer,
    HotelSerializer,
    HotelSearchSerializer,
    HotelRoomTypeAvailabilitySerializer,
    HotelRoomTypeV2RequestSerializer,
    HotelSearchV2Serializer,
)
import jdatetime

def hotel_chain_create(name: str) -> HotelChain:
    chain, created = HotelChain.objects.get_or_create(name=name)
    if not created:
        raise ValueError(f"Chain '{name}' exists.")
    return chain

def hotel_create(chain_name: str, city_name: str, name: str, rating: float, amenities: dict, price: float) -> Hotel:
    chain = HotelChain.objects.get(name=chain_name)
    city = City.objects.get(name=city_name)
    hotel = Hotel.objects.create(
        chain=chain, city=city, name=name, stars=rating,
        custom_amenities=amenities
    )
    return hotel

def hotel_update_availability(hotel_id: int, date: str, rooms: int):
    # Celery task stub
    hotel = Hotel.objects.get(id=hotel_id)
    # Update provider offerings instead of direct hotel availability
    # This would need to be implemented based on business logic
    pass

def get_hotel_room_types_service(hotel_id, check_in=None, check_out=None):
    """Service to process hotel room types data with optional date filtering"""
    try:
        if check_in and check_out:
            serializer = HotelRoomTypeAvailabilitySerializer(data={'check_in': check_in, 'check_out': check_out})
            serializer.is_valid(raise_exception=True)
            check_in = serializer.validated_data['check_in']
            check_out = serializer.validated_data['check_out']
        else:
            raise ValueError("Both check_in and check_out dates are required")

        hotel_room_types, hotel = get_hotel_room_types_queryset(hotel_id, check_in, check_out)
        room_types_data = HotelRoomTypeSerializer(hotel_room_types, many=True, context={'check_in': check_in, 'check_out': check_out}).data
        
        return {
            'hotel_id': hotel_id,
            'hotel_name': hotel.name,
            'room_types': room_types_data
        }, status.HTTP_200_OK
    except serializers.ValidationError as e:
        return {'error': str(e)}, status.HTTP_400_BAD_REQUEST
    except ValueError as e:
        return {'error': str(e)}, status.HTTP_400_BAD_REQUEST


def _build_availability_window(offering):
    jalali_start = jdatetime.date.fromgregorian(date=offering.start_date)
    jalali_end = jdatetime.date.fromgregorian(date=offering.end_date)
    return {
        'provider_id': offering.provider_id,
        'provider_name': offering.provider.name,
        'room_type_id': offering.room_type_id,
        'room_type_name': offering.room_type.name,
        'available_rooms': offering.available_rooms,
        'price_per_night': float(offering.price_per_night),
        'currency': offering.currency,
        'refundable': offering.refundable,
        'sponsored': offering.sponsored,
        'month': jalali_start.strftime('%Y-%m'),
        'start_date': offering.start_date.isoformat(),
        'end_date': offering.end_date.isoformat(),
        'start_date_jalali': jalali_start.strftime('%Y-%m-%d'),
        'end_date_jalali': jalali_end.strftime('%Y-%m-%d'),
    }


def get_hotel_room_types_v2_service(hotel_id, month=None, start_date=None, end_date=None):
    """Service to process hotel room types availability windows using month/start/end parameters."""
    try:
        serializer = HotelRoomTypeV2RequestSerializer(data={
            'month': month,
            'start_date': start_date,
            'end_date': end_date,
        })
        serializer.is_valid(raise_exception=True)
        params = serializer.validated_data
        start = params['start_date_gregorian']
        end = params['end_date_gregorian']

        # Fetch offerings for the hotel within the requested window
        offerings = (
            ProviderHotelOffering.objects
            .filter(
                hotel_id=hotel_id,
                is_active=True,
                start_date__lte=end,
                end_date__gte=start,
            )
            .select_related('provider', 'room_type', 'hotel')
            .order_by('room_type__name', 'provider__name', 'start_date')
        )

        if not offerings.exists():
            return {
                'hotel_id': hotel_id,
                'hotel_name': None,
                'filters': {
                    'month': params['month'],
                    'start_date': params['start_date_jalali'].strftime('%Y-%m-%d'),
                    'end_date': params['end_date_jalali'].strftime('%Y-%m-%d'),
                },
                'room_type_availability': [],
                'message': 'No availability windows found for the requested period.'
            }, status.HTTP_200_OK

        hotel_name = offerings.first().hotel.name
        room_type_windows = {}

        for offering in offerings:
            entry = room_type_windows.setdefault(offering.room_type_id, {
                'room_type_id': offering.room_type_id,
                'room_type_name': offering.room_type.name,
                'availability_windows': []
            })
            entry['availability_windows'].append(_build_availability_window(offering))

        response = {
            'hotel_id': hotel_id,
            'hotel_name': hotel_name,
            'filters': {
                'month': params['month'],
                'start_date': params['start_date_jalali'].strftime('%Y-%m-%d'),
                'end_date': params['end_date_jalali'].strftime('%Y-%m-%d'),
            },
            'room_type_availability': list(room_type_windows.values())
        }

        return response, status.HTTP_200_OK
    except serializers.ValidationError as e:
        return {'error': str(e)}, status.HTTP_400_BAD_REQUEST
    except ValueError as e:
        return {'error': str(e)}, status.HTTP_400_BAD_REQUEST

def search_hotels_service(request):
    """Service to process hotel search with filtering and pagination"""
    try:
        serializer = HotelSearchSerializer(data=request.GET)
        serializer.is_valid(raise_exception=True)
        params = serializer.validated_data

        # Handle empty check-in/check-out dates by finding nearest available dates
        check_in = params.get('departure_date')
        check_out = params.get('exit_date')
        
        if check_in is None and check_out is None:
            # Find nearest available dates for the destination
            check_in, check_out = find_nearest_available_dates(
                destination=params['destination'],
                rooms_count=params['rooms'],
                total_guests=params['adult_guests'] + params['children_guests'],
                amenities=params.get('amenities', '') or '',
                min_rating=params.get('min_rating', 0),
                neighborhoods=params.get('neighborhoods', '') or ''
            )
            
            if check_in is None or check_out is None:
                # Get filterable amenities even when no hotels found
                from accommodations.models import Amenity
                from .serializers import AmenitySerializer
                filterable_amenities = Amenity.objects.filter(is_filterable=True).order_by('display_order', 'category', 'name')
                amenities_data = AmenitySerializer(filterable_amenities, many=True).data
                
                return {
                    'hotels': [],
                    'pagination': {
                        'current_page': params['page'],
                        'total_pages': 0,
                        'total_hotels': 0,
                        'has_next': False,
                        'has_previous': False,
                        'next_page': None,
                        'previous_page': None
                    },
                    'search_criteria': {
                        'destination': params['destination'],
                        'departure_date': None,
                        'exit_date': None,
                        'rooms': params['rooms'],
                        'adult_guests': params['adult_guests'],
                        'children_guests': params['children_guests'],
                        'amenities': params.get('amenities', '').split(',') if params.get('amenities') else [],
                        'min_rating': params['min_rating'],
                        'neighborhoods': params.get('neighborhoods', '').split(',') if params.get('neighborhoods') else [],
                        'sort_by': params.get('sort_by')
                    },
                    'filterable_amenities': amenities_data,
                    'message': 'No hotels available for the specified criteria'
                }, status.HTTP_200_OK

        selector_params = {
            'destination': params['destination'],
            'rooms_count': params['rooms'],
            'total_guests': params['adult_guests'] + params['children_guests'],
            'amenities': params.get('amenities', '') or '',
            'min_rating': params.get('min_rating', 0),
            'neighborhoods': params.get('neighborhoods', '') or '',
            'sort_by': params.get('sort_by'),
            'page': params.get('page', 1),
            'check_in': check_in,  # Use found or provided check-in date
            'check_out': check_out  # Use found or provided check-out date
        }

        hotels_page, paginator = get_hotel_search_queryset(selector_params)

        # Pass context for price calculation
        serializer_context = {
            'check_in': check_in,
            'check_out': check_out,
            'rooms_count': params['rooms'],
            'adult_guests': params['adult_guests'],
            'children_guests': params['children_guests']
        }
        hotels_data = HotelSerializer(hotels_page, many=True, context=serializer_context).data

        # Get filterable amenities
        from accommodations.models import Amenity
        from .serializers import AmenitySerializer
        filterable_amenities = Amenity.objects.filter(is_filterable=True).order_by('display_order', 'category', 'name')
        amenities_data = AmenitySerializer(filterable_amenities, many=True).data

        # Determine what dates to show in search_criteria
        if params.get('departure_date') is not None and params.get('exit_date') is not None:
            # User provided dates - show them as provided (in Jalali format)
            search_departure_date = params.get('original_departure_date')
            search_exit_date = params.get('original_exit_date')
        else:
            # Dates were automatically determined - convert to Jalali format
            if check_in:
                jalali_check_in = jdatetime.date.fromgregorian(date=check_in)
                search_departure_date = jalali_check_in.strftime('%Y-%m-%d')
            else:
                search_departure_date = None
            
            if check_out:
                jalali_check_out = jdatetime.date.fromgregorian(date=check_out)
                search_exit_date = jalali_check_out.strftime('%Y-%m-%d')
            else:
                search_exit_date = None

        response_data = {
            'hotels': hotels_data,
            'pagination': {
                'current_page': params['page'],
                'total_pages': paginator.num_pages,
                'total_hotels': paginator.count,
                'has_next': hotels_page.has_next(),
                'has_previous': hotels_page.has_previous(),
                'next_page': hotels_page.next_page_number() if hotels_page.has_next() else None,
                'previous_page': hotels_page.previous_page_number() if hotels_page.has_previous() else None
            },
            'search_criteria': {
                'destination': params['destination'],
                'departure_date': search_departure_date,
                'exit_date': search_exit_date,
                'rooms': params['rooms'],
                'adult_guests': params['adult_guests'],
                'children_guests': params['children_guests'],
                'amenities': params.get('amenities', '').split(',') if params.get('amenities') else [],
                'min_rating': params['min_rating'],
                'neighborhoods': params.get('neighborhoods', '').split(',') if params.get('neighborhoods') else [],
                'sort_by': params.get('sort_by')
            },
            'filterable_amenities': amenities_data
        }
        
        # Add a message if dates were automatically determined
        if params.get('departure_date') is None and params.get('exit_date') is None:
            response_data['message'] = f'Dates automatically determined (Jalali): {search_departure_date} to {search_exit_date}'
        
        return response_data, status.HTTP_200_OK
    except serializers.ValidationError as e:
        return {'error': str(e)}, status.HTTP_400_BAD_REQUEST
    except ValueError as e:
        return {'error': str(e)}, status.HTTP_400_BAD_REQUEST
    except Exception as e:
        return {'error': f'Server error: {str(e)}'}, status.HTTP_500_INTERNAL_SERVER_ERROR


def search_hotels_v2_service(request):
    """Service to process hotel search (v2) using explicit month/start/end parameters."""
    try:
        serializer = HotelSearchV2Serializer(data=request.GET)
        serializer.is_valid(raise_exception=True)
        params = serializer.validated_data

        start = params['start_date_gregorian']
        end = params['end_date_gregorian']

        selector_params = {
            'destination': params['destination'],
            'rooms_count': params['rooms'],
            'total_guests': params['adult_guests'] + params['children_guests'],
            'amenities': params.get('amenities', '') or '',
            'min_rating': params.get('min_rating', 0),
            'neighborhoods': params.get('neighborhoods', '') or '',
            'sort_by': params.get('sort_by'),
            'page': params.get('page', 1),
            'check_in': start,
            'check_out': end,
        }

        hotels_page, paginator = get_hotel_search_queryset(selector_params)

        serializer_context = {
            'check_in': start,
            'check_out': end,
            'rooms_count': params['rooms'],
            'adult_guests': params['adult_guests'],
            'children_guests': params['children_guests']
        }
        hotels_data = HotelSerializer(hotels_page, many=True, context=serializer_context).data

        # Attach availability windows for each hotel
        for index, hotel in enumerate(hotels_page):
            offerings = (
                ProviderHotelOffering.objects
                .filter(
                    hotel=hotel,
                    is_active=True,
                    start_date__lte=end,
                    end_date__gte=start,
                )
                .select_related('provider', 'room_type')
                .order_by('room_type__name', 'provider__name', 'start_date')
            )
            hotels_data[index]['availability_windows'] = [
                _build_availability_window(offering) for offering in offerings
            ]

        from accommodations.models import Amenity
        from .serializers import AmenitySerializer
        filterable_amenities = Amenity.objects.filter(is_filterable=True).order_by('display_order', 'category', 'name')
        amenities_data = AmenitySerializer(filterable_amenities, many=True).data

        response_data = {
            'hotels': hotels_data,
            'pagination': {
                'current_page': params['page'],
                'total_pages': paginator.num_pages,
                'total_hotels': paginator.count,
                'has_next': hotels_page.has_next(),
                'has_previous': hotels_page.has_previous(),
                'next_page': hotels_page.next_page_number() if hotels_page.has_next() else None,
                'previous_page': hotels_page.previous_page_number() if hotels_page.has_previous() else None
            },
            'search_criteria': {
                'destination': params['destination'],
                'month': params['month'],
                'start_date': params['start_date_jalali'].strftime('%Y-%m-%d'),
                'end_date': params['end_date_jalali'].strftime('%Y-%m-%d'),
                'rooms': params['rooms'],
                'adult_guests': params['adult_guests'],
                'children_guests': params['children_guests'],
                'amenities': params.get('amenities', '').split(',') if params.get('amenities') else [],
                'min_rating': params['min_rating'],
                'neighborhoods': params.get('neighborhoods', '').split(',') if params.get('neighborhoods') else [],
                'sort_by': params.get('sort_by')
            },
            'filterable_amenities': amenities_data
        }

        return response_data, status.HTTP_200_OK
    except serializers.ValidationError as e:
        return {'error': str(e)}, status.HTTP_400_BAD_REQUEST
    except ValueError as e:
        return {'error': str(e)}, status.HTTP_400_BAD_REQUEST
    except Exception as e:
        return {'error': f'Server error: {str(e)}'}, status.HTTP_500_INTERNAL_SERVER_ERROR
