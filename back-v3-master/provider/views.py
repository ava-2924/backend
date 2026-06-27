from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from .services import (
    get_hotel_room_types_service,
    get_hotel_room_types_v2_service,
    search_hotels_service,
    search_hotels_v2_service,
)
from .serializers import HotelRoomTypeSerializer, HotelSerializer, HotelSearchSerializer, AmenitySerializer
from .signals import get_provider_room_type_availability_summary
from .models import Provider
from accommodations.models import Amenity

class HotelRoomTypesAPIView(APIView):
    @swagger_auto_schema(
        operation_description="Retrieve room types for a specific hotel by hotel ID, filtered by check-in and check-out dates.",
        manual_parameters=[
            openapi.Parameter(
                'hotel_id',
                openapi.IN_PATH,
                description="ID of the hotel to retrieve room types for",
                type=openapi.TYPE_INTEGER,
                required=True
            ),
            openapi.Parameter(
                'check_in',
                openapi.IN_QUERY,
                description="Check-in date in YYYY-MM-DD format (Jalali calendar)",
                type=openapi.TYPE_STRING,
                required=True
            ),
            openapi.Parameter(
                'check_out',
                openapi.IN_QUERY,
                description="Check-out date in YYYY-MM-DD format (Jalali calendar)",
                type=openapi.TYPE_STRING,
                required=True
            ),
        ],
        responses={
            200: openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'hotel_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Hotel ID'),
                    'hotel_name': openapi.Schema(type=openapi.TYPE_STRING, description='Hotel name'),
                    'room_types': openapi.Schema(
                        type=openapi.TYPE_ARRAY,
                        items=openapi.Schema(
                            type=openapi.TYPE_OBJECT,
                            properties={
                                'id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Room type ID'),
                                'name': openapi.Schema(type=openapi.TYPE_STRING, description='Room type name'),
                                'capacity': openapi.Schema(type=openapi.TYPE_INTEGER, description='Room capacity'),
                                'bed_configuration': openapi.Schema(type=openapi.TYPE_STRING, description='Bed configuration'),
                                'total_rooms': openapi.Schema(type=openapi.TYPE_INTEGER, description='Total number of rooms'),
                                'available_rooms': openapi.Schema(type=openapi.TYPE_INTEGER, description='Number of available rooms for the date range'),
                                                'hotel_name': openapi.Schema(type=openapi.TYPE_STRING, description='Name of the hotel'),
                                                'price_per_night': openapi.Schema(type=openapi.TYPE_NUMBER, description='Price per night from provider'),
                                                'total_price': openapi.Schema(
                                                    type=openapi.TYPE_OBJECT,
                                                    properties={
                                                        'base_price': openapi.Schema(type=openapi.TYPE_NUMBER, description='Total price for all rooms and nights'),
                                                        'price_per_night': openapi.Schema(type=openapi.TYPE_NUMBER, description='Price per night'),
                                                        'nights': openapi.Schema(type=openapi.TYPE_INTEGER, description='Number of nights'),
                                                        'rooms': openapi.Schema(type=openapi.TYPE_INTEGER, description='Number of rooms'),
                                                        'adults': openapi.Schema(type=openapi.TYPE_INTEGER, description='Number of adults'),
                                                        'children': openapi.Schema(type=openapi.TYPE_INTEGER, description='Number of children'),
                                                        'currency': openapi.Schema(type=openapi.TYPE_STRING, description='Currency'),
                                                    },
                                                    nullable=True,
                                                    description='Detailed price breakdown'
                                                ),
                                                'provider_name': openapi.Schema(type=openapi.TYPE_STRING, description='Provider name'),
                                                'provider_hotel_offering_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Provider Hotel Offering ID for booking', nullable=True),
                            }
                        ),
                        description='List of available room types for the hotel'
                    )
                }
            ),
            400: openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'error': openapi.Schema(type=openapi.TYPE_STRING, description='Error message')
                }
            )
        }
    )
    def get(self, request, hotel_id):
        try:
            check_in = request.query_params.get('check_in')
            check_out = request.query_params.get('check_out')
            response_data = get_hotel_room_types_service(hotel_id, check_in, check_out)
            return Response(response_data)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class HotelRoomTypesV2APIView(APIView):
    @swagger_auto_schema(
        operation_description="Retrieve room type availability windows for a specific hotel (v2). Provide month, start, and end dates in Jalali format.",
        manual_parameters=[
            openapi.Parameter('hotel_id', openapi.IN_PATH, description="Hotel ID", type=openapi.TYPE_INTEGER, required=True),
            openapi.Parameter('month', openapi.IN_QUERY, description="Month in YYYY-MM format (Jalali calendar)", type=openapi.TYPE_STRING, required=True),
            openapi.Parameter('start_date', openapi.IN_QUERY, description="Start date in YYYY-MM-DD format (Jalali calendar)", type=openapi.TYPE_STRING, required=True),
            openapi.Parameter('end_date', openapi.IN_QUERY, description="End date in YYYY-MM-DD format (Jalali calendar)", type=openapi.TYPE_STRING, required=True),
        ],
        responses={
            200: openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'hotel_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Hotel ID'),
                    'hotel_name': openapi.Schema(type=openapi.TYPE_STRING, description='Hotel name'),
                    'filters': openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        properties={
                            'month': openapi.Schema(type=openapi.TYPE_STRING, description='Requested month (Jalali YYYY-MM)'),
                            'start_date': openapi.Schema(type=openapi.TYPE_STRING, description='Requested start date (Jalali)'),
                            'end_date': openapi.Schema(type=openapi.TYPE_STRING, description='Requested end date (Jalali)'),
                        }
                    ),
                    'room_type_availability': openapi.Schema(
                        type=openapi.TYPE_ARRAY,
                        items=openapi.Schema(
                            type=openapi.TYPE_OBJECT,
                            properties={
                                'room_type_id': openapi.Schema(type=openapi.TYPE_INTEGER),
                                'room_type_name': openapi.Schema(type=openapi.TYPE_STRING),
                                'availability_windows': openapi.Schema(
                                    type=openapi.TYPE_ARRAY,
                                    items=openapi.Schema(
                                        type=openapi.TYPE_OBJECT,
                                        properties={
                                            'provider_id': openapi.Schema(type=openapi.TYPE_INTEGER),
                                            'provider_name': openapi.Schema(type=openapi.TYPE_STRING),
                                            'available_rooms': openapi.Schema(type=openapi.TYPE_INTEGER),
                                            'price_per_night': openapi.Schema(type=openapi.TYPE_NUMBER),
                                            'currency': openapi.Schema(type=openapi.TYPE_STRING),
                                            'refundable': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                                            'sponsored': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                                            'month': openapi.Schema(type=openapi.TYPE_STRING, description='Availability month (Jalali YYYY-MM)'),
                                            'start_date': openapi.Schema(type=openapi.TYPE_STRING, description='Start date (Gregorian ISO)'),
                                            'end_date': openapi.Schema(type=openapi.TYPE_STRING, description='End date (Gregorian ISO)'),
                                            'start_date_jalali': openapi.Schema(type=openapi.TYPE_STRING),
                                            'end_date_jalali': openapi.Schema(type=openapi.TYPE_STRING),
                                        }
                                    ),
                                    description='Availability windows for this room type'
                                )
                            }
                        ),
                        description='List of room types with availability windows'
                    )
                }
            ),
            400: openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={'error': openapi.Schema(type=openapi.TYPE_STRING, description='Error message')}
            )
        }
    )
    def get(self, request, hotel_id):
        try:
            month = request.query_params.get('month')
            start_date = request.query_params.get('start_date')
            end_date = request.query_params.get('end_date')
            response_data, status_code = get_hotel_room_types_v2_service(hotel_id, month, start_date, end_date)
            return Response(response_data, status=status_code)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

class HotelSearchAPIView(APIView):
    @swagger_auto_schema(
        operation_description="Search hotels with filtering and pagination. Check-in and check-out dates are optional - if not provided, the system will automatically find the nearest available dates for hotels in the destination.",
        manual_parameters=[
            openapi.Parameter(
                'destination',
                openapi.IN_QUERY,
                description="Search destination",
                type=openapi.TYPE_STRING,
                required=True
            ),
            openapi.Parameter(
                'departure_date',
                openapi.IN_QUERY,
                description="Check-in date in YYYY-MM-DD format (Jalali calendar) - OPTIONAL",
                type=openapi.TYPE_STRING,
                required=False
            ),
            openapi.Parameter(
                'exit_date',
                openapi.IN_QUERY,
                description="Check-out date in YYYY-MM-DD format (Jalali calendar) - OPTIONAL",
                type=openapi.TYPE_STRING,
                required=False
            ),
            openapi.Parameter(
                'rooms',
                openapi.IN_QUERY,
                description="Number of rooms",
                type=openapi.TYPE_INTEGER,
                required=True
            ),
            openapi.Parameter(
                'adult_guests',
                openapi.IN_QUERY,
                description="Number of adult guests",
                type=openapi.TYPE_INTEGER,
                required=True
            ),
            openapi.Parameter(
                'children_guests',
                openapi.IN_QUERY,
                description="Number of children guests",
                type=openapi.TYPE_INTEGER,
                required=False
            ),
            openapi.Parameter(
                'amenities',
                openapi.IN_QUERY,
                description="List of amenity english names (comma-separated, e.g., 'free-wifi,pet-friendly')",
                type=openapi.TYPE_STRING,
                required=False
            ),
            openapi.Parameter(
                'min_rating',
                openapi.IN_QUERY,
                description="Minimum star rating",
                type=openapi.TYPE_NUMBER,
                required=False
            ),
            openapi.Parameter(
                'neighborhoods',
                openapi.IN_QUERY,
                description="List of neighborhoods (comma-separated)",
                type=openapi.TYPE_STRING,
                required=False
            ),
            openapi.Parameter(
                'sort_by',
                openapi.IN_QUERY,
                description="Sort hotels by price: 'price_asc' for کم به زیاد (low to high - default), 'price_desc' for زیاد به کم (high to low)",
                type=openapi.TYPE_STRING,
                enum=['price_asc', 'price_desc'],
                default='price_asc',
                required=False
            ),
            openapi.Parameter(
                'page',
                openapi.IN_QUERY,
                description="Page number",
                type=openapi.TYPE_INTEGER,
                required=False
            ),
        ],
        responses={
            200: openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'hotels': openapi.Schema(
                        type=openapi.TYPE_ARRAY,
                        items=openapi.Schema(
                            type=openapi.TYPE_OBJECT,
                            properties={
                                'id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Hotel ID'),
                                'name': openapi.Schema(type=openapi.TYPE_STRING, description='Hotel name'),
                                'city': openapi.Schema(type=openapi.TYPE_STRING, description='City name'),
                                'address': openapi.Schema(type=openapi.TYPE_STRING, description='Hotel address'),
                                'stars': openapi.Schema(type=openapi.TYPE_INTEGER, description='Hotel star rating'),
                                'image_url': openapi.Schema(type=openapi.TYPE_STRING, description='Hotel image URL', nullable=True),
                                'amenities': openapi.Schema(
                                    type=openapi.TYPE_ARRAY,
                                    items=openapi.Schema(type=openapi.TYPE_STRING),
                                    description='List of hotel amenities'
                                ),
                                'external_ratings': openapi.Schema(
                                    type=openapi.TYPE_OBJECT,
                                    properties={
                                        'average_rating': openapi.Schema(type=openapi.TYPE_NUMBER, description='Average rating'),
                                        'total_sites': openapi.Schema(type=openapi.TYPE_INTEGER, description='Total number of rating sites'),
                                        'total_review_count': openapi.Schema(type=openapi.TYPE_INTEGER, description='Total review count'),
                                        'reviews': openapi.Schema(
                                            type=openapi.TYPE_ARRAY,
                                            items=openapi.Schema(
                                                type=openapi.TYPE_OBJECT,
                                                properties={
                                                    'site_name': openapi.Schema(type=openapi.TYPE_STRING, description='Site name'),
                                                    'rating': openapi.Schema(type=openapi.TYPE_NUMBER, description='Rating'),
                                                    'review_count': openapi.Schema(type=openapi.TYPE_INTEGER, description='Review count'),
                                                }
                                            ),
                                            description='Reviews from different sites'
                                        )
                                    },
                                    description='External ratings summary',
                                    nullable=True
                                ),
                                'tags': openapi.Schema(
                                    type=openapi.TYPE_ARRAY,
                                    items=openapi.Schema(type=openapi.TYPE_STRING),
                                    description='Hotel tags'
                                ),
                                'seo': openapi.Schema(
                                    type=openapi.TYPE_OBJECT,
                                    properties={
                                        'title': openapi.Schema(type=openapi.TYPE_STRING, description='SEO title'),
                                        'description': openapi.Schema(type=openapi.TYPE_STRING, description='SEO description'),
                                        'keywords': openapi.Schema(
                                            type=openapi.TYPE_ARRAY,
                                            items=openapi.Schema(type=openapi.TYPE_STRING),
                                            description='SEO keywords'
                                        )
                                    },
                                    description='SEO data'
                                ),
                                'sponsored': openapi.Schema(type=openapi.TYPE_BOOLEAN, description='Whether the hotel is sponsored'),
                                'refundable': openapi.Schema(type=openapi.TYPE_BOOLEAN, description='Whether the hotel booking is refundable'),
                                'lat': openapi.Schema(type=openapi.TYPE_NUMBER, description='Hotel latitude', nullable=True),
                                'lng': openapi.Schema(type=openapi.TYPE_NUMBER, description='Hotel longitude', nullable=True),
                                'currency': openapi.Schema(type=openapi.TYPE_STRING, description='Hotel currency'),
                                'price_per_night': openapi.Schema(type=openapi.TYPE_NUMBER, description='Minimum price per night', nullable=True),
                                'total_price': openapi.Schema(
                                    type=openapi.TYPE_OBJECT,
                                    properties={
                                        'base_price': openapi.Schema(type=openapi.TYPE_NUMBER, description='Total price for all rooms and nights'),
                                        'price_per_night': openapi.Schema(type=openapi.TYPE_NUMBER, description='Price per night'),
                                        'nights': openapi.Schema(type=openapi.TYPE_INTEGER, description='Number of nights'),
                                        'rooms': openapi.Schema(type=openapi.TYPE_INTEGER, description='Number of rooms'),
                                        'adults': openapi.Schema(type=openapi.TYPE_INTEGER, description='Number of adults'),
                                        'children': openapi.Schema(type=openapi.TYPE_INTEGER, description='Number of children'),
                                        'currency': openapi.Schema(type=openapi.TYPE_STRING, description='Currency'),
                                    },
                                    nullable=True,
                                    description='Detailed price breakdown'
                                ),
                                'created_at': openapi.Schema(type=openapi.TYPE_STRING, format='date-time', description='Creation timestamp'),
                                'updated_at': openapi.Schema(type=openapi.TYPE_STRING, format='date-time', description='Update timestamp'),
                            }
                        ),
                        description='List of hotels matching the search criteria'
                    ),
                    'pagination': openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        properties={
                            'current_page': openapi.Schema(type=openapi.TYPE_INTEGER, description='Current page number'),
                            'total_pages': openapi.Schema(type=openapi.TYPE_INTEGER, description='Total number of pages'),
                            'total_hotels': openapi.Schema(type=openapi.TYPE_INTEGER, description='Total number of hotels'),
                            'has_next': openapi.Schema(type=openapi.TYPE_BOOLEAN, description='Has next page'),
                            'has_previous': openapi.Schema(type=openapi.TYPE_BOOLEAN, description='Has previous page'),
                            'next_page': openapi.Schema(type=openapi.TYPE_INTEGER, description='Next page number', nullable=True),
                            'previous_page': openapi.Schema(type=openapi.TYPE_INTEGER, description='Previous page number', nullable=True),
                        }
                    ),
                    'search_criteria': openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        properties={
                            'destination': openapi.Schema(type=openapi.TYPE_STRING, description='Search destination'),
                            'departure_date': openapi.Schema(type=openapi.TYPE_STRING, description='Check-in date (optional - if empty, nearest available dates will be found)', nullable=True),
                            'exit_date': openapi.Schema(type=openapi.TYPE_STRING, description='Check-out date (optional - if empty, nearest available dates will be found)', nullable=True),
                            'rooms': openapi.Schema(type=openapi.TYPE_INTEGER, description='Number of rooms'),
                            'adult_guests': openapi.Schema(type=openapi.TYPE_INTEGER, description='Number of adult guests'),
                            'children_guests': openapi.Schema(type=openapi.TYPE_INTEGER, description='Number of children guests'),
                            'amenities': openapi.Schema(type=openapi.TYPE_STRING, description='List of amenities', nullable=True),
                            'min_rating': openapi.Schema(type=openapi.TYPE_NUMBER, description='Minimum star rating'),
                            'neighborhoods': openapi.Schema(type=openapi.TYPE_STRING, description='List of neighborhoods', nullable=True),
                            'sort_by': openapi.Schema(type=openapi.TYPE_STRING, description='Sort by price: price_asc (کم به زیاد) or price_desc (زیاد به کم)', nullable=True),
                            'page': openapi.Schema(type=openapi.TYPE_INTEGER, description='Page number'),
                        }
                    ),
                    'filterable_amenities': openapi.Schema(
                        type=openapi.TYPE_ARRAY,
                        items=openapi.Schema(
                            type=openapi.TYPE_OBJECT,
                            properties={
                                'id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Amenity ID'),
                                'name': openapi.Schema(type=openapi.TYPE_STRING, description='Amenity name (Persian)'),
                                'english_name': openapi.Schema(type=openapi.TYPE_STRING, description='English name (use this for filtering)'),
                                'display_order': openapi.Schema(type=openapi.TYPE_INTEGER, description='Display order'),
                            }
                        ),
                        description='List of amenities available for filtering'
                    ),
                    'message': openapi.Schema(type=openapi.TYPE_STRING, description='Additional information about the search results', nullable=True)
                }
            ),
            400: openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'error': openapi.Schema(type=openapi.TYPE_STRING, description='Error message')
                }
            ),
            500: openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'error': openapi.Schema(type=openapi.TYPE_STRING, description='Server error message')
                }
            )
        }
    )
    def get(self, request):
        try:
            response_data, status_code = search_hotels_service(request)
            return Response(response_data, status=status_code)
        except Exception as e:
            return Response({'error': f'Server error: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class HotelSearchV2APIView(APIView):
    @swagger_auto_schema(
        operation_description="Search hotels (v2) using month/start/end to represent provider availability windows.",
        manual_parameters=[
            openapi.Parameter('destination', openapi.IN_QUERY, description="Search destination", type=openapi.TYPE_STRING, required=True),
            openapi.Parameter('month', openapi.IN_QUERY, description="Month in YYYY-MM format (Jalali calendar)", type=openapi.TYPE_STRING, required=True),
            openapi.Parameter('start_date', openapi.IN_QUERY, description="Start date in YYYY-MM-DD format (Jalali calendar)", type=openapi.TYPE_STRING, required=True),
            openapi.Parameter('end_date', openapi.IN_QUERY, description="End date in YYYY-MM-DD format (Jalali calendar)", type=openapi.TYPE_STRING, required=True),
            openapi.Parameter('rooms', openapi.IN_QUERY, description="Number of rooms", type=openapi.TYPE_INTEGER, required=True),
            openapi.Parameter('adult_guests', openapi.IN_QUERY, description="Number of adult guests", type=openapi.TYPE_INTEGER, required=True),
            openapi.Parameter('children_guests', openapi.IN_QUERY, description="Number of children guests", type=openapi.TYPE_INTEGER, required=False),
            openapi.Parameter('amenities', openapi.IN_QUERY, description="List of amenity english names (comma-separated)", type=openapi.TYPE_STRING, required=False),
            openapi.Parameter('min_rating', openapi.IN_QUERY, description="Minimum star rating", type=openapi.TYPE_NUMBER, required=False),
            openapi.Parameter('neighborhoods', openapi.IN_QUERY, description="List of neighborhoods (comma-separated)", type=openapi.TYPE_STRING, required=False),
            openapi.Parameter('sort_by', openapi.IN_QUERY, description="Sort by price: 'price_asc' or 'price_desc'", type=openapi.TYPE_STRING, enum=['price_asc', 'price_desc'], required=False),
            openapi.Parameter('page', openapi.IN_QUERY, description="Page number", type=openapi.TYPE_INTEGER, required=False),
        ],
        responses={
            200: openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'hotels': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT)),
                    'pagination': openapi.Schema(type=openapi.TYPE_OBJECT),
                    'search_criteria': openapi.Schema(type=openapi.TYPE_OBJECT),
                    'filterable_amenities': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Schema(type=openapi.TYPE_OBJECT))
                }
            ),
            400: openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={'error': openapi.Schema(type=openapi.TYPE_STRING, description='Error message')}
            ),
            500: openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={'error': openapi.Schema(type=openapi.TYPE_STRING, description='Server error message')}
            )
        }
    )
    def get(self, request):
        try:
            response_data, status_code = search_hotels_v2_service(request)
            return Response(response_data, status=status_code)
        except Exception as e:
            return Response({'error': f'Server error: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class RoomAvailabilitySummaryAPIView(APIView):
    @swagger_auto_schema(
        operation_description="Get room type availability summary for providers. Shows total availability time for each room type that providers have selected.",
        manual_parameters=[
            openapi.Parameter(
                'provider_id',
                openapi.IN_QUERY,
                description="Provider ID to get summary for (optional, if not provided returns all providers)",
                type=openapi.TYPE_INTEGER,
                required=False
            ),
        ],
        responses={
            200: openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'providers': openapi.Schema(
                        type=openapi.TYPE_ARRAY,
                        items=openapi.Schema(
                            type=openapi.TYPE_OBJECT,
                            properties={
                                'provider': openapi.Schema(
                                    type=openapi.TYPE_OBJECT,
                                    properties={
                                        'id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Provider ID'),
                                        'name': openapi.Schema(type=openapi.TYPE_STRING, description='Provider name'),
                                        'stars': openapi.Schema(type=openapi.TYPE_NUMBER, description='Provider rating'),
                                        'is_active': openapi.Schema(type=openapi.TYPE_BOOLEAN, description='Provider active status'),
                                    }
                                ),
                                'room_type_availability': openapi.Schema(
                                    type=openapi.TYPE_ARRAY,
                                    items=openapi.Schema(
                                        type=openapi.TYPE_OBJECT,
                                        properties={
                                            'hotel': openapi.Schema(
                                                type=openapi.TYPE_OBJECT,
                                                properties={
                                                    'id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Hotel ID'),
                                                    'name': openapi.Schema(type=openapi.TYPE_STRING, description='Hotel name'),
                                                    'city': openapi.Schema(type=openapi.TYPE_STRING, description='City name'),
                                                }
                                            ),
                                            'room_type': openapi.Schema(
                                                type=openapi.TYPE_OBJECT,
                                                properties={
                                                    'id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Room type ID'),
                                                    'name': openapi.Schema(type=openapi.TYPE_STRING, description='Room type name'),
                                                    'capacity': openapi.Schema(type=openapi.TYPE_INTEGER, description='Room capacity'),
                                                }
                                            ),
                                            'total_availability_days': openapi.Schema(type=openapi.TYPE_INTEGER, description='Total days this room type is available'),
                                            'offerings_count': openapi.Schema(type=openapi.TYPE_INTEGER, description='Number of offerings for this room type'),
                                            'offerings': openapi.Schema(
                                                type=openapi.TYPE_ARRAY,
                                                items=openapi.Schema(
                                                    type=openapi.TYPE_OBJECT,
                                                    properties={
                                                        'id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Offering ID'),
                                                        'start_date': openapi.Schema(type=openapi.TYPE_STRING, description='Start date'),
                                                        'end_date': openapi.Schema(type=openapi.TYPE_STRING, description='End date'),
                                                        'duration_days': openapi.Schema(type=openapi.TYPE_INTEGER, description='Duration in days'),
                                                        'available_rooms': openapi.Schema(type=openapi.TYPE_INTEGER, description='Available rooms'),
                                                        'price_per_night': openapi.Schema(type=openapi.TYPE_NUMBER, description='Price per night'),
                                                    }
                                                )
                                            ),
                                        }
                                    )
                                ),
                            }
                        )
                    )
                }
            ),
            400: openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'error': openapi.Schema(type=openapi.TYPE_STRING, description='Error message')
                }
            )
        }
    )
    def get(self, request):
        try:
            provider_id = request.query_params.get('provider_id')
            
            if provider_id:
                try:
                    providers = [Provider.objects.get(id=provider_id)]
                except Provider.DoesNotExist:
                    return Response({'error': f'Provider with ID {provider_id} does not exist'}, 
                                  status=status.HTTP_400_BAD_REQUEST)
            else:
                providers = Provider.objects.all().order_by('name')
            
            response_data = []
            
            for provider in providers:
                summary = get_provider_room_type_availability_summary(provider)
                
                provider_data = {
                    'provider': {
                        'id': provider.id,
                        'name': provider.name,
                        'stars': float(provider.stars),
                        'is_active': provider.is_active
                    },
                    'room_type_availability': []
                }
                
                for item in summary:
                    room_type_data = {
                        'hotel': {
                            'id': item['hotel'].id,
                            'name': item['hotel'].name,
                            'city': item['hotel'].city.name if item['hotel'].city else None
                        },
                        'room_type': {
                            'id': item['room_type'].id,
                            'name': item['room_type'].name,
                            'capacity': item['room_type'].capacity
                        },
                        'total_availability_days': item['total_availability_days'],
                        'offerings_count': item['offerings_count'],
                        'offerings': [
                            {
                                'id': offering.id,
                                'start_date': offering.start_date.isoformat(),
                                'end_date': offering.end_date.isoformat(),
                                'duration_days': offering.duration_days,
                                'available_rooms': offering.available_rooms,
                                'price_per_night': float(offering.price_per_night)
                            }
                            for offering in item['offerings']
                        ]
                    }
                    provider_data['room_type_availability'].append(room_type_data)
                
                response_data.append(provider_data)
            
            return Response({'providers': response_data}, status=status.HTTP_200_OK)
            
        except Exception as e:
            return Response({'error': f'Server error: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class FilterableAmenitiesAPIView(APIView):
    @swagger_auto_schema(
        operation_description="Get list of amenities that can be used as search filters",
        responses={
            200: openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'amenities': openapi.Schema(
                        type=openapi.TYPE_ARRAY,
                        items=openapi.Schema(
                            type=openapi.TYPE_OBJECT,
                            properties={
                                'id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Amenity ID'),
                                'name': openapi.Schema(type=openapi.TYPE_STRING, description='Amenity name (Persian)'),
                                'english_name': openapi.Schema(type=openapi.TYPE_STRING, description='English name (use this for filtering)'),
                                'display_order': openapi.Schema(type=openapi.TYPE_INTEGER, description='Display order'),
                            }
                        ),
                        description='List of amenities that can be used in search filters'
                    )
                }
            ),
            500: openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'error': openapi.Schema(type=openapi.TYPE_STRING, description='Error message')
                }
            )
        }
    )
    def get(self, request):
        try:
            # Get all amenities marked as filterable
            amenities = Amenity.objects.filter(is_filterable=True).order_by('display_order', 'category', 'name')
            serializer = AmenitySerializer(amenities, many=True)
            
            return Response({
                'amenities': serializer.data
            }, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': f'Server error: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
