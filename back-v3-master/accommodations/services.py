from .models import HotelChain, Hotel
from locations.models import City
from rest_framework import serializers, status
from .selectors import get_hotel_room_types_queryset, get_hotel_search_queryset, find_nearest_available_dates
from .serializers import HotelRoomTypeSerializer, HotelSerializer, HotelSearchSerializer, HotelRoomTypeAvailabilitySerializer

def hotel_chain_create(name: str) -> HotelChain:
    chain, created = HotelChain.objects.get_or_create(name=name)
    if not created:
        raise ValueError(f"Chain '{name}' exists.")
    return chain

def hotel_create(chain_name: str, city_name: str, name: str, rating: float, amenities: dict, price: float) -> Hotel:
    chain = HotelChain.objects.get(name=chain_name)
    city = City.objects.get(name=city_name)
    hotel = Hotel.objects.create(
        chain=chain, city=city, name=name, rating=rating,
        amenities=amenities, price_per_night=price
    )
    return hotel

def hotel_update_availability(hotel_id: int, date: str, rooms: int):
    # Celery task stub
    hotel = Hotel.objects.get(id=hotel_id)
    hotel.availability[date] = rooms
    hotel.save()
    # from config.settings.celery import app; @app.task def sync_availability(): ...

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
                amenities=params.get('amenities', ''),
                min_rating=params.get('min_rating', 0),
                neighborhoods=params.get('neighborhoods', '')
            )
            
            if check_in is None or check_out is None:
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
                        'amenities': params['amenities'].split(',') if params['amenities'] else [],
                        'min_rating': params['min_rating'],
                        'max_price': params.get('max_price'),
                        'neighborhoods': params['neighborhoods'].split(',') if params['neighborhoods'] else []
                    },
                    'message': 'No hotels available for the specified criteria'
                }, status.HTTP_200_OK

        selector_params = {
            'destination': params['destination'],
            'rooms_count': params['rooms'],
            'total_guests': params['adult_guests'] + params['children_guests'],
            'amenities': params.get('amenities', ''),
            'min_rating': params.get('min_rating', 0),
            'max_price': params.get('max_price'),
            'neighborhoods': params.get('neighborhoods', ''),
            'page': params.get('page', 1),
            'check_in': check_in,  # Use found or provided check-in date
            'check_out': check_out  # Use found or provided check-out date
        }

        hotels_page, paginator = get_hotel_search_queryset(selector_params)

        hotels_data = HotelSerializer(hotels_page, many=True).data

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
                'departure_date': check_in.isoformat() if check_in else None,
                'exit_date': check_out.isoformat() if check_out else None,
                'rooms': params['rooms'],
                'adult_guests': params['adult_guests'],
                'children_guests': params['children_guests'],
                'amenities': params['amenities'].split(',') if params['amenities'] else [],
                'min_rating': params['min_rating'],
                'max_price': params.get('max_price'),
                'neighborhoods': params['neighborhoods'].split(',') if params['neighborhoods'] else []
            }
        }
        
        # Add a message if dates were automatically determined
        if params.get('departure_date') is None and params.get('exit_date') is None:
            response_data['message'] = f'Dates automatically determined: {check_in.strftime("%Y-%m-%d")} to {check_out.strftime("%Y-%m-%d")}'
        
        return response_data, status.HTTP_200_OK
    except serializers.ValidationError as e:
        return {'error': str(e)}, status.HTTP_400_BAD_REQUEST
    except ValueError as e:
        return {'error': str(e)}, status.HTTP_400_BAD_REQUEST
    except Exception as e:
        return {'error': f'Server error: {str(e)}'}, status.HTTP_500_INTERNAL_SERVER_ERROR