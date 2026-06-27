from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from .models import Order, OrderHotelItem, OrderFlightItem
from .serializers import (
    OrderSerializer,
    OrderHotelItemSerializer, OrderFlightItemSerializer,
    TourOrderCreateSerializer
)


class OrderListAPIView(generics.ListAPIView):
    """
    API endpoint to list all orders for the authenticated user.
    Returns orders ordered by creation date (newest first).
    """
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """
        Return orders for the current authenticated user.
        Orders are ordered by creation date (newest first).
        """
        queryset = Order.objects.filter(user=self.request.user).prefetch_related(
            'hotel_items__tour_hotel_option__hotel',
            'hotel_items__tour_hotel_option__room_types__room_type',
            'hotel_items__tour_hotel_option__stop__package',
            'flight_items__tour_flight_option__package',
            'flight_items__tour_flight_option__package__agency',
            'tour_package',
            'departure'
        ).select_related(
            'user',
            'tour_package',
            'departure'
        ).order_by('-created_at')  # Newest orders first
        
        # Optional filtering by status
        status = self.request.query_params.get('status', None)
        if status:
            queryset = queryset.filter(status=status.upper())
        
        # Optional filtering by payment_status
        payment_status = self.request.query_params.get('payment_status', None)
        if payment_status:
            queryset = queryset.filter(payment_status=payment_status.upper())
        
        return queryset
    
    @swagger_auto_schema(
        operation_summary="Get user's order list",
        operation_description="""
        List all orders for the authenticated user.
        
        **Authentication Required:** Yes (JWT token)
        
        **Query Parameters:**
        - `status` (optional): Filter by order status (PENDING, CONFIRMED, PAID, CANCELLED, COMPLETED, REFUNDED)
        - `payment_status` (optional): Filter by payment status (PENDING, PAID, FAILED, REFUNDED, PARTIAL_REFUND)
        
        **Response:**
        Returns a list of orders with complete details including:
        - Order information (order_number, status, payment_status, dates)
        - Pricing breakdown (subtotal, tax, service fee, total)
        - Hotel items (if any) with hotel details, room types, dates
        - Flight items (if any) with flight details, routes, airlines
        - Tour package information
        - Passenger information
        - Contact and emergency contact details
        
        Orders are returned in descending order by creation date (newest first).
        """,
        manual_parameters=[
            openapi.Parameter(
                'status',
                openapi.IN_QUERY,
                description="Filter orders by status",
                type=openapi.TYPE_STRING,
                enum=['PENDING', 'CONFIRMED', 'PAID', 'CANCELLED', 'COMPLETED', 'REFUNDED']
            ),
            openapi.Parameter(
                'payment_status',
                openapi.IN_QUERY,
                description="Filter orders by payment status",
                type=openapi.TYPE_STRING,
                enum=['PENDING', 'PAID', 'FAILED', 'REFUNDED', 'PARTIAL_REFUND']
            ),
        ],
        responses={
            200: openapi.Response(
                description="List of user orders",
                schema=OrderSerializer(many=True)
            ),
            401: "Unauthorized - Authentication required"
        }
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class OrderDetailAPIView(generics.RetrieveAPIView):
    """
    API endpoint to retrieve a specific order by ID
    """
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'id'
    
    def get_queryset(self):
        """Return orders for the current user"""
        return Order.objects.filter(user=self.request.user).prefetch_related(
            'hotel_items__tour_hotel_option__hotel',
            'hotel_items__tour_hotel_option__room_types__room_type',
            'hotel_items__tour_hotel_option__stop__package',
            'flight_items__tour_flight_option__package',
            'flight_items__tour_flight_option__package__agency',
            'tour_package',
            'departure'
        ).select_related(
            'user',
            'tour_package',
            'departure'
        )
    
    @swagger_auto_schema(
        operation_description="Retrieve details of a specific order by ID",
        responses={
            200: OrderSerializer,
            404: 'Order not found'
        }
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class TourOrderCreateAPIView(generics.CreateAPIView):
    """
    API endpoint to create a new order from tour app data
    Accepts tour package, departure, hotel option, flight options, and passenger information
    """
    queryset = Order.objects.all()
    serializer_class = TourOrderCreateSerializer
    permission_classes = [IsAuthenticated]
    
    @swagger_auto_schema(
        operation_summary="Create order from tour app data",
        operation_description="Create a new order based on tour package selection. "
        "User must be authenticated (JWT token required). Contact information will be taken from the authenticated user's profile. "
        "\n\n**⚠️ REQUIRED WORKFLOW (Best Practice):**\n"
        "This endpoint requires all booking data to be provided in the request body. "
        "You MUST follow these steps:\n\n"
        "1. **Get Summary:** Call `GET /tour/booking/session/summary/` to retrieve all booking data from session\n"
        "2. **Extract Data:** Extract the required fields from the summary response:\n"
        "   - `package_id` from `summary.room.package_id`\n"
        "   - `departure_id` from `summary.room.departure_id`\n"
        "   - `hotel_option_id` from `summary.room.hotel_option_id` (or from hotel search API results)\n"
        "   - `room_types` from `summary.room.room_types` (array of room types with hotel_option_room_type_id and count)\n"
        "   - `flight_option_ids` from `summary.flight.flight_option_ids`\n"
        "   - `rooms` from `summary.search_params.rooms`\n"
        "   - `passengers` from `summary.passenger.passengers`\n"
        "   - `hotel_total_price` from `summary.room.total_price` (OPTIONAL but recommended - total price for all nights)\n"
        "3. **Create Order:** Send the extracted data to this endpoint in the request body\n\n"
        "**Note on Pricing:**\n"
        "The session stores both `price_pernight` (price of all passengers per night) and `total_price` (price_pernight × nights). "
        "When creating an order, you can pass `hotel_total_price` from `summary.room.total_price` to use the exact price from the session. "
        "If not provided, the system will recalculate the price based on room types and nights.\n\n"
        "**Why this workflow?**\n"
        "- ✅ **Transparency:** You see exactly what data is being submitted\n"
        "- ✅ **User Experience:** Enables review/confirmation pages\n"
        "- ✅ **Security:** Explicit data validation and verification\n"
        "- ✅ **Debugging:** Easier to troubleshoot issues\n"
        "- ✅ **Best Practices:** Follows RESTful API design principles\n\n"
        "**Optional Fields:**\n"
        "You can also send 'phone_number' and/or 'username' for verification. "
        "If 'phone_number' is provided, it will override the user's phone in the order. "
        "If 'username' is provided, it must match the authenticated user's username.",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            required=['package_id', 'departure_id', 'hotel_option_id', 'room_types', 'flight_option_ids', 'rooms', 'passengers'],
            properties={
                'package_id': openapi.Schema(
                    type=openapi.TYPE_INTEGER,
                    description='Tour package ID (REQUIRED - retrieve from summary.room.package_id)'
                ),
                'departure_id': openapi.Schema(
                    type=openapi.TYPE_INTEGER,
                    description='Departure ID (REQUIRED - retrieve from summary.room.departure_id)'
                ),
                'hotel_option_id': openapi.Schema(
                    type=openapi.TYPE_INTEGER,
                    description='Hotel option ID (REQUIRED - retrieve from hotel search API results or summary.room.hotel_option_id)'
                ),
                'room_types': openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    description='List of room types with counts (REQUIRED - retrieve from summary.room.room_types)',
                    items=openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        required=['hotel_option_room_type_id', 'count'],
                        properties={
                            'hotel_option_room_type_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Hotel option room type ID'),
                            'count': openapi.Schema(type=openapi.TYPE_INTEGER, description='Number of rooms of this type'),
                            'name': openapi.Schema(type=openapi.TYPE_STRING, description='Room type name (optional)'),
                            'bed_configuration': openapi.Schema(type=openapi.TYPE_STRING, description='Bed configuration (optional)'),
                        }
                    )
                ),
                'flight_option_ids': openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    items=openapi.Schema(type=openapi.TYPE_INTEGER),
                    description='List of selected flight option IDs (REQUIRED - retrieve from summary.flight.flight_option_ids)'
                ),
                'rooms': openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    items=openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        properties={
                            'adults': openapi.Schema(
                                type=openapi.TYPE_INTEGER,
                                description='Number of adults in this room'
                            ),
                            'children': openapi.Schema(
                                type=openapi.TYPE_ARRAY,
                                items=openapi.Schema(
                                    type=openapi.TYPE_OBJECT,
                                    properties={
                                        'age': openapi.Schema(
                                            type=openapi.TYPE_INTEGER,
                                            description='Age of the child (only age is required, name is not needed)'
                                        ),
                                    },
                                    required=['age']
                                ),
                                description='List of children with their ages only (name field is not required)'
                            ),
                            'children_without_bed': openapi.Schema(
                                type=openapi.TYPE_INTEGER,
                                description='Number of children without bed'
                            ),
                        },
                        required=['adults']
                    ),
                    description='Room selection details (REQUIRED - retrieve from summary.search_params.rooms). Note: children array items only need age, not name.'
                ),
                'passengers': openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    items=openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        required=['first_name_en', 'last_name_en', 'first_name_fa', 'last_name_fa', 
                                 'date_of_birth', 'gender', 'country_of_birth', 'passport_number', 
                                 'passport_expiry_date', 'passport_issuing_country', 'national_id_number'],
                        properties={
                            'first_name_en': openapi.Schema(type=openapi.TYPE_STRING, description='First name in English'),
                            'last_name_en': openapi.Schema(type=openapi.TYPE_STRING, description='Last name in English'),
                            'first_name_fa': openapi.Schema(type=openapi.TYPE_STRING, description='First name in Persian'),
                            'last_name_fa': openapi.Schema(type=openapi.TYPE_STRING, description='Last name in Persian'),
                            'date_of_birth': openapi.Schema(type=openapi.TYPE_STRING, format='date', description='Date of birth in YYYY-MM-DD format (Gregorian)'),
                            'gender': openapi.Schema(type=openapi.TYPE_STRING, enum=['MALE', 'FEMALE', 'M', 'F', 'آقا', 'خانم'], description='Gender'),
                            'country_of_birth': openapi.Schema(type=openapi.TYPE_STRING, description='Country of birth'),
                            'passport_number': openapi.Schema(type=openapi.TYPE_STRING, description='Passport number'),
                            'passport_expiry_date': openapi.Schema(type=openapi.TYPE_STRING, format='date', description='Passport expiry date in YYYY-MM-DD format (Gregorian)'),
                            'passport_issuing_country': openapi.Schema(type=openapi.TYPE_STRING, description='Passport issuing country'),
                            'national_id_number': openapi.Schema(type=openapi.TYPE_STRING, description='National ID number'),
                        }
                    ),
                    description='List of passenger information (REQUIRED - retrieve from summary.passenger.passengers)'
                ),
                'phone_number': openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description='Phone number for verification (optional). If provided, will override authenticated user\'s phone.'
                ),
                'username': openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description='Username for verification (optional). If provided, must match authenticated user.'
                ),
                'emergency_contact': openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'name': openapi.Schema(type=openapi.TYPE_STRING),
                        'phone': openapi.Schema(type=openapi.TYPE_STRING),
                        'relationship': openapi.Schema(type=openapi.TYPE_STRING),
                    },
                    description='Emergency contact information (optional)'
                ),
                'notes': openapi.Schema(
                    type=openapi.TYPE_STRING,
                    description='Order notes (optional)'
                ),
                'customer_type': openapi.Schema(
                    type=openapi.TYPE_STRING,
                    enum=['INDIVIDUAL', 'BUSINESS', 'AGENCY', 'CORPORATE', 'GROUP'],
                    description='Type of customer (optional)'
                ),
                'hotel_total_price': openapi.Schema(
                    type=openapi.TYPE_NUMBER,
                    description='Total hotel price from session (OPTIONAL but recommended). Retrieve from `summary.room.total_price` after calling `/tour/booking/session/summary/`. This is the price_pernight × nights value. If provided, will be used instead of recalculating. If not provided, the system will calculate the price based on room types and nights.'
                ),
            }
        ),
        responses={
            201: openapi.Response(
                description='Order created successfully',
                schema=OrderSerializer
            ),
            400: 'Bad Request - Validation Error'
        }
    )
    def post(self, request, *args, **kwargs):
        from tour.utils.booking_session import BookingSessionManager
        
        manager = BookingSessionManager(request)
        
        # Workflow 1 (RECOMMENDED): Require data in request body from summary endpoint
        # This ensures transparency, allows review/confirmation, and follows best practices
        order_data = {
            'package_id': request.data.get('package_id'),
            'departure_id': request.data.get('departure_id'),
            'hotel_option_id': request.data.get('hotel_option_id'),
            'room_types': request.data.get('room_types', []),
            'flight_option_ids': request.data.get('flight_option_ids', []),
            'rooms': request.data.get('rooms', []),
            'passengers': request.data.get('passengers', []),
        }
        
        # Validate that all required fields are provided in request body
        missing_fields = []
        if not order_data.get('package_id'):
            missing_fields.append('package_id')
        if not order_data.get('departure_id'):
            missing_fields.append('departure_id')
        if not order_data.get('hotel_option_id'):
            missing_fields.append('hotel_option_id')
        if not order_data.get('room_types'):
            missing_fields.append('room_types')
        if not order_data.get('flight_option_ids'):
            missing_fields.append('flight_option_ids')
        if not order_data.get('rooms'):
            missing_fields.append('rooms')
        if not order_data.get('passengers'):
            missing_fields.append('passengers')
        
        if missing_fields:
            # Check if session has data (for helpful error message)
            session_has_data = False
            try:
                is_complete, _ = manager.validate_booking_complete()
                session_has_data = is_complete
            except:
                pass
            
            error_msg = {
                'error': 'Missing required fields in request body',
                'missing_fields': missing_fields,
                'workflow': 'Please follow the recommended workflow:',
                'steps': [
                    '1. Call GET /tour/booking/session/summary/ to retrieve booking data',
                    '2. Extract the required fields from the summary response',
                    '3. Send the extracted data to this endpoint in the request body'
                ],
                'example': {
                    'package_id': 'from summary.room.package_id',
                    'departure_id': 'from summary.room.departure_id',
                    'hotel_option_id': 'from hotel search API results or summary.room.hotel_option_id',
                    'room_types': 'from summary.room.room_types (array with hotel_option_room_type_id and count)',
                    'flight_option_ids': 'from summary.flight.flight_option_ids',
                    'rooms': 'from summary.search_params.rooms',
                    'passengers': 'from summary.passenger.passengers',
                    'hotel_total_price': 'from summary.room.total_price (optional but recommended)'
                }
            }
            
            if session_has_data:
                error_msg['note'] = 'Booking data exists in session. Please retrieve it using /tour/booking/session/summary/ and include it in the request body.'
            
            return Response(error_msg, status=status.HTTP_400_BAD_REQUEST)
        
        # Additional security: Verify session consistency (optional but recommended)
        # This ensures the data being sent matches what's in the session
        try:
            session_room_selection = manager.get_room_selection()
            session_flight_selection = manager.get_flight_selection()
            
            # Verify package_id and departure_id match session (helps prevent tampering)
            if session_room_selection:
                if session_room_selection.get('package_id') != order_data['package_id']:
                    return Response(
                        {
                            'error': 'Package ID mismatch',
                            'message': 'The package_id in the request does not match the session data. Please retrieve fresh data from /tour/booking/session/summary/'
                        },
                        status=status.HTTP_400_BAD_REQUEST
                    )
                if session_room_selection.get('departure_id') != order_data['departure_id']:
                    return Response(
                        {
                            'error': 'Departure ID mismatch',
                            'message': 'The departure_id in the request does not match the session data. Please retrieve fresh data from /tour/booking/session/summary/'
                        },
                        status=status.HTTP_400_BAD_REQUEST
                    )
        except Exception:
            # If session verification fails, still proceed with validation
            # The serializer validation will catch any invalid data
            pass
        
        # Add optional fields from request
        if 'phone_number' in request.data:
            order_data['phone_number'] = request.data['phone_number']
        if 'username' in request.data:
            order_data['username'] = request.data['username']
        if 'emergency_contact' in request.data:
            order_data['emergency_contact'] = request.data['emergency_contact']
        if 'notes' in request.data:
            order_data['notes'] = request.data['notes']
        if 'customer_type' in request.data:
            order_data['customer_type'] = request.data['customer_type']
        
        # Create order
        serializer = self.get_serializer(data=order_data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        order = serializer.save()
        
        # Clear session after successful order
        manager.clear_booking()
        
        # Return the created order using the full OrderSerializer
        return Response(
            OrderSerializer(order).data,
            status=status.HTTP_201_CREATED
        )
