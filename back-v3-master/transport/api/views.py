from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from .services import search_flights_service


class FlightSearchAPIView(APIView):
    @swagger_auto_schema(
        operation_description="Search for round-trip flights with combinations of outbound and return flights",
        manual_parameters=[
            openapi.Parameter(
                'origin',
                openapi.IN_QUERY,
                description="Origin city name (e.g., 'تهران', 'مشهد')",
                type=openapi.TYPE_STRING,
                required=True
            ),
            openapi.Parameter(
                'destination',
                openapi.IN_QUERY,
                description="Destination city name (e.g., 'تهران', 'مشهد')",
                type=openapi.TYPE_STRING,
                required=True
            ),
            openapi.Parameter(
                'departure_date',
                openapi.IN_QUERY,
                description="Departure date in YYYY-MM-DD format (Jalali calendar)",
                type=openapi.TYPE_STRING,
                required=True
            ),
            openapi.Parameter(
                'return_date',
                openapi.IN_QUERY,
                description="Return date in YYYY-MM-DD format (Jalali calendar)",
                type=openapi.TYPE_STRING,
                required=True
            ),
            openapi.Parameter(
                'adult_passengers',
                openapi.IN_QUERY,
                description="Number of adult passengers",
                type=openapi.TYPE_INTEGER,
                required=True
            ),
            openapi.Parameter(
                'child_passengers',
                openapi.IN_QUERY,
                description="Number of child passengers",
                type=openapi.TYPE_INTEGER,
                default=0,
                required=False
            ),
            openapi.Parameter(
                'sort_by',
                openapi.IN_QUERY,
                description="Sort by price: 'price_asc' (low to high - default), 'price_desc' (high to low)",
                type=openapi.TYPE_STRING,
                enum=['price_asc', 'price_desc'],
                default='price_asc',
                required=False
            ),
        ],
        responses={
            200: openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'combinations': openapi.Schema(
                        type=openapi.TYPE_ARRAY,
                        items=openapi.Schema(
                            type=openapi.TYPE_OBJECT,
                            properties={
                                'outbound_flight': openapi.Schema(
                                    type=openapi.TYPE_OBJECT,
                                    properties={
                                        'flight_id': openapi.Schema(type=openapi.TYPE_INTEGER),
                                        'provider_flight_offering_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Provider Flight Offering ID for booking'),
                                        'flight_number': openapi.Schema(type=openapi.TYPE_STRING),
                                        'airline_name': openapi.Schema(type=openapi.TYPE_STRING),
                                        'airline_code': openapi.Schema(type=openapi.TYPE_STRING),
                                        'origin': openapi.Schema(type=openapi.TYPE_STRING),
                                        'destination': openapi.Schema(type=openapi.TYPE_STRING),
                                        'departure_time': openapi.Schema(type=openapi.TYPE_STRING, format='time'),
                                        'arrival_time': openapi.Schema(type=openapi.TYPE_STRING, format='time'),
                                        'duration_minutes': openapi.Schema(type=openapi.TYPE_INTEGER),
                                        'date': openapi.Schema(type=openapi.TYPE_STRING, format='date'),
                                        'price_per_seat': openapi.Schema(type=openapi.TYPE_NUMBER),
                                        'available_seats': openapi.Schema(type=openapi.TYPE_INTEGER),
                                        'provider_name': openapi.Schema(type=openapi.TYPE_STRING),
                                        'currency': openapi.Schema(type=openapi.TYPE_STRING),
                                    }
                                ),
                                'return_flight': openapi.Schema(
                                    type=openapi.TYPE_OBJECT,
                                    properties={
                                        'flight_id': openapi.Schema(type=openapi.TYPE_INTEGER),
                                        'provider_flight_offering_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Provider Flight Offering ID for booking'),
                                        'flight_number': openapi.Schema(type=openapi.TYPE_STRING),
                                        'airline_name': openapi.Schema(type=openapi.TYPE_STRING),
                                        'airline_code': openapi.Schema(type=openapi.TYPE_STRING),
                                        'origin': openapi.Schema(type=openapi.TYPE_STRING),
                                        'destination': openapi.Schema(type=openapi.TYPE_STRING),
                                        'departure_time': openapi.Schema(type=openapi.TYPE_STRING, format='time'),
                                        'arrival_time': openapi.Schema(type=openapi.TYPE_STRING, format='time'),
                                        'duration_minutes': openapi.Schema(type=openapi.TYPE_INTEGER),
                                        'date': openapi.Schema(type=openapi.TYPE_STRING, format='date'),
                                        'price_per_seat': openapi.Schema(type=openapi.TYPE_NUMBER),
                                        'available_seats': openapi.Schema(type=openapi.TYPE_INTEGER),
                                        'provider_name': openapi.Schema(type=openapi.TYPE_STRING),
                                        'currency': openapi.Schema(type=openapi.TYPE_STRING),
                                    }
                                ),
                                'total_price': openapi.Schema(type=openapi.TYPE_NUMBER, description='Total price for all passengers (outbound + return)'),
                                'price_breakdown': openapi.Schema(
                                    type=openapi.TYPE_OBJECT,
                                    properties={
                                        'outbound_price': openapi.Schema(type=openapi.TYPE_NUMBER),
                                        'return_price': openapi.Schema(type=openapi.TYPE_NUMBER),
                                        'price_per_passenger': openapi.Schema(type=openapi.TYPE_NUMBER),
                                        'adult_passengers': openapi.Schema(type=openapi.TYPE_INTEGER),
                                        'child_passengers': openapi.Schema(type=openapi.TYPE_INTEGER),
                                        'currency': openapi.Schema(type=openapi.TYPE_STRING),
                                    }
                                ),
                            }
                        ),
                        description='List of all possible flight combinations (outbound + return)'
                    ),
                    'search_criteria': openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        properties={
                            'origin': openapi.Schema(type=openapi.TYPE_STRING),
                            'destination': openapi.Schema(type=openapi.TYPE_STRING),
                            'departure_date': openapi.Schema(type=openapi.TYPE_STRING),
                            'return_date': openapi.Schema(type=openapi.TYPE_STRING),
                            'adult_passengers': openapi.Schema(type=openapi.TYPE_INTEGER),
                            'child_passengers': openapi.Schema(type=openapi.TYPE_INTEGER),
                            'total_passengers': openapi.Schema(type=openapi.TYPE_INTEGER),
                            'sort_by': openapi.Schema(type=openapi.TYPE_STRING),
                        }
                    ),
                    'total_combinations': openapi.Schema(type=openapi.TYPE_INTEGER, description='Total number of flight combinations'),
                    'message': openapi.Schema(type=openapi.TYPE_STRING, description='Additional information', nullable=True),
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
        """
        Search for round-trip flight combinations
        Returns all combinations of outbound (origin→destination) and return (destination→origin) flights
        """
        try:
            response_data, status_code = search_flights_service(request)
            return Response(response_data, status=status_code)
        except Exception as e:
            return Response({'error': f'Server error: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
