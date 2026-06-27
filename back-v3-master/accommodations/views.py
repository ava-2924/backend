from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from .services import get_hotel_room_types_service, search_hotels_service
from .serializers import HotelRoomTypeSerializer, HotelSerializer, HotelSearchSerializer
from .models import HotelRoomType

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
                description="List of amenities (comma-separated)",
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
                'max_price',
                openapi.IN_QUERY,
                description="Maximum price per night",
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
                                'neighborhood': openapi.Schema(type=openapi.TYPE_STRING, description='Neighborhood name', nullable=True),
                                'address': openapi.Schema(type=openapi.TYPE_STRING, description='Hotel address'),
                                'stars': openapi.Schema(type=openapi.TYPE_INTEGER, description='Hotel star rating'),
                                'star_display': openapi.Schema(type=openapi.TYPE_STRING, description='Star rating display'),
                                'chain': openapi.Schema(type=openapi.TYPE_STRING, description='Hotel chain name', nullable=True),
                                'image_url': openapi.Schema(type=openapi.TYPE_STRING, description='Hotel image URL', nullable=True),
                                'amenities': openapi.Schema(
                                    type=openapi.TYPE_ARRAY,
                                    items=openapi.Schema(
                                        type=openapi.TYPE_OBJECT,
                                        properties={
                                            'id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Amenity ID'),
                                            'name': openapi.Schema(type=openapi.TYPE_STRING, description='Amenity name'),
                                            'category': openapi.Schema(type=openapi.TYPE_STRING, description='Amenity category', nullable=True),
                                            'icon': openapi.Schema(type=openapi.TYPE_STRING, description='Amenity icon class', nullable=True),
                                        }
                                    ),
                                    description='List of hotel amenities'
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
                            'max_price': openapi.Schema(type=openapi.TYPE_NUMBER, description='Maximum price per night', nullable=True),
                            'neighborhoods': openapi.Schema(type=openapi.TYPE_STRING, description='List of neighborhoods', nullable=True),
                            'page': openapi.Schema(type=openapi.TYPE_INTEGER, description='Page number'),
                        }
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


class SimpleHotelRoomTypesAPIView(APIView):
    """
    Simple API to get room types for a hotel without requiring dates.
    Used by Django admin to populate room type dropdowns.
    """
    def get(self, request, hotel_id):
        try:
            # Get all room types for this hotel
            hotel_room_types = HotelRoomType.objects.filter(hotel_id=hotel_id).select_related('room_type', 'hotel')
            
            room_types = []
            for hrt in hotel_room_types:
                room_types.append({
                    'id': hrt.room_type.id,
                    'name': hrt.room_type.name,
                    'capacity': hrt.room_type.capacity,
                    'bed_configuration': hrt.room_type.bed_configuration,
                    'total_rooms': hrt.total_rooms,
                    'hotel_name': hrt.hotel.name,
                })
            
            return Response({
                'hotel_id': hotel_id,
                'hotel_name': hotel_room_types.first().hotel.name if hotel_room_types.exists() else '',
                'room_types': room_types
            })
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)