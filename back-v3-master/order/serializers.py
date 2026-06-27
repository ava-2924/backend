from rest_framework import serializers
from .models import Order, OrderHotelItem, OrderHotelRoomType, OrderFlightItem
from users.models import CustomUser
from decimal import Decimal
import jdatetime


class OrderHotelRoomTypeSerializer(serializers.ModelSerializer):
    """Serializer for room types within a hotel item"""
    room_type_name = serializers.CharField(source='hotel_option_room_type.room_type.name', read_only=True)
    bed_configuration = serializers.CharField(source='hotel_option_room_type.room_type.bed_configuration', read_only=True)
    
    class Meta:
        model = OrderHotelRoomType
        fields = [
            'id', 'hotel_option_room_type', 'room_type_name', 'bed_configuration',
            'count', 'unit_price', 'total_price', 'created_at'
        ]
        read_only_fields = ['id', 'total_price', 'created_at']


class OrderHotelItemSerializer(serializers.ModelSerializer):
    """Serializer for hotel items in an order (tour-based only)"""
    hotel_name = serializers.CharField(source='tour_hotel_option.hotel.name', read_only=True)
    provider_name = serializers.SerializerMethodField()
    room_types = OrderHotelRoomTypeSerializer(many=True, read_only=True)
    
    class Meta:
        model = OrderHotelItem
        fields = [
            'id', 'tour_hotel_option', 'hotel_name', 'provider_name', 'room_types',
            'check_in_date', 'check_out_date', 'rooms_count', 'guests_count',
            'nights_count', 'total_price', 'guest_names', 'special_requests',
            'created_at'
        ]
        read_only_fields = ['id', 'nights_count', 'total_price', 'created_at']
    
    def get_provider_name(self, obj):
        """Get provider name from tour option"""
        if obj.tour_hotel_option and obj.tour_hotel_option.stop and obj.tour_hotel_option.stop.package:
            return obj.tour_hotel_option.stop.package.agency.name
        return None


class OrderFlightItemSerializer(serializers.ModelSerializer):
    """Serializer for flight items in an order (tour-based only)"""
    flight_number = serializers.SerializerMethodField()
    airline_name = serializers.SerializerMethodField()
    provider_name = serializers.SerializerMethodField()
    route = serializers.SerializerMethodField()
    
    class Meta:
        model = OrderFlightItem
        fields = [
            'id', 'tour_flight_option', 'flight_number', 'airline_name', 'provider_name', 'route',
            'departure_date', 'passengers_count', 'unit_price', 'total_price',
            'passenger_names', 'seat_preferences', 'special_requests', 'created_at'
        ]
        read_only_fields = ['id', 'total_price', 'created_at']
    
    def get_flight_number(self, obj):
        """Get flight number from tour option (first route if multiple)"""
        if obj.tour_flight_option:
            routes = obj.tour_flight_option.routes.all()
            if routes.exists():
                return routes.first().route_number
        return None
    
    def get_airline_name(self, obj):
        """Get airline name from tour option (first route if multiple)"""
        if obj.tour_flight_option:
            routes = obj.tour_flight_option.routes.all()
            if routes.exists() and routes.first().company:
                return routes.first().company.name
        return None
    
    def get_provider_name(self, obj):
        """Get provider name from tour option"""
        if obj.tour_flight_option and obj.tour_flight_option.package:
            return obj.tour_flight_option.package.agency.name
        return None
    
    def get_route(self, obj):
        """Get route information from tour option (first route if multiple)"""
        if obj.tour_flight_option:
            routes = obj.tour_flight_option.routes.all()
            if routes.exists():
                route = routes.first()
                origin_name = route.origin.name if route.origin else "Unknown"
                dest_name = route.destination.name if route.destination else "Unknown"
                return f"{origin_name} → {dest_name}"
        return None


class OrderSerializer(serializers.ModelSerializer):
    """Serializer for orders with nested items"""
    hotel_items = OrderHotelItemSerializer(many=True, required=False)
    flight_items = OrderFlightItemSerializer(many=True, required=False)
    user_email = serializers.EmailField(source='user.email', read_only=True)
    status_display = serializers.SerializerMethodField(read_only=True)
    payment_status_display = serializers.SerializerMethodField(read_only=True)
    pricing_summary = serializers.SerializerMethodField(read_only=True)
    tour_package_title = serializers.CharField(source='tour_package.title', read_only=True, allow_null=True)
    tour_package_id = serializers.IntegerField(source='tour_package.id', read_only=True, allow_null=True)
    
    # Persian translations for order statuses
    STATUS_PERSIAN = {
        'PENDING': 'در انتظار تایید',
        'CONFIRMED': 'تایید شده',
        'PAID': 'پرداخت شده',
        'CANCELLED': 'لغو شده',
        'COMPLETED': 'تکمیل شده',
        'REFUNDED': 'بازگشت وجه شده',
    }
    
    # Persian translations for payment statuses
    PAYMENT_STATUS_PERSIAN = {
        'PENDING': 'در انتظار پرداخت',
        'PAID': 'پرداخت شده',
        'FAILED': 'پرداخت ناموفق',
        'REFUNDED': 'بازگشت وجه شده',
        'PARTIAL_REFUND': 'بازگشت وجه جزئی',
    }
    
    def get_status_display(self, obj):
        """Return Persian translation of order status"""
        return self.STATUS_PERSIAN.get(obj.status, obj.get_status_display())
    
    def get_payment_status_display(self, obj):
        """Return Persian translation of payment status"""
        return self.PAYMENT_STATUS_PERSIAN.get(obj.payment_status, obj.get_payment_status_display())
    
    class Meta:
        model = Order
        fields = [
            'id', 'order_number', 'user', 'user_email', 'customer_type',
            'status', 'status_display', 'payment_status', 'payment_status_display',
            'subtotal', 'tax_amount', 'service_fee', 'total_amount', 'pricing_summary',
            'check_in_date', 'check_out_date', 'departure_date',
            'customer_name', 'customer_email', 'customer_phone',
            'tour_package', 'tour_package_id', 'tour_package_title', 'departure',
            'passengers', 'contact_info', 'emergency_contact',
            'notes', 'metadata', 'hotel_items', 'flight_items',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'order_number', 'subtotal', 'total_amount', 'created_at', 'updated_at']
    
    def get_pricing_summary(self, obj):
        """Get a clear pricing breakdown"""
        return {
            'subtotal': float(obj.subtotal),
            'tax_amount': float(obj.tax_amount),
            'service_fee': float(obj.service_fee),
            'total_amount': float(obj.total_amount),
            'currency': 'تومان',
            'breakdown': {
                'hotel_total': float(sum((item.total_price for item in obj.hotel_items.all()), Decimal('0'))),
                'flight_total': float(sum((item.total_price for item in obj.flight_items.all()), Decimal('0'))),
            }
        }


class TourOrderCreateSerializer(serializers.Serializer):
    """
    Serializer for creating orders from tour app data
    Accepts tour package, departure, hotel option, flight options, and passenger info
    """
    # Tour app data
    package_id = serializers.IntegerField(required=True, help_text="Tour package ID")
    departure_id = serializers.IntegerField(required=True, help_text="Departure ID")
    hotel_option_id = serializers.IntegerField(required=True, help_text="Hotel option ID (from hotel search API)")
    room_types = serializers.ListField(
        child=serializers.DictField(),
        required=True,
        allow_empty=False,
        help_text="List of room types with counts. Each item must have: hotel_option_room_type_id (required), count (required). Optional: name, bed_configuration"
    )
    flight_option_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=True,
        allow_empty=False,
        help_text="List of selected flight option IDs"
    )
    
    # Room selection details
    rooms = serializers.ListField(
        child=serializers.DictField(),
        required=True,
        help_text="Room selection details. Each room should have: "
        "adults (number), children (array of objects with 'age' field only), "
        "children_without_bed (number). "
        "You can extract the 'arrangement' field from each selected room option in the hotel room API response. "
        "Note: children array items only need 'age', not 'name'."
    )
    
    # Passenger information
    passengers = serializers.ListField(
        child=serializers.DictField(),
        required=True,
        help_text="List of passenger information. Each passenger must include: "
        "first_name_en (English first name), last_name_en (English last name), "
        "first_name_fa (Persian first name), last_name_fa (Persian last name), "
        "date_of_birth (YYYY-MM-DD Gregorian), gender (MALE/FEMALE/M/F/آقا/خانم), "
        "country_of_birth, passport_number, passport_expiry_date (YYYY-MM-DD Gregorian), "
        "passport_issuing_country, national_id_number"
    )
    emergency_contact = serializers.DictField(
        required=False,
        allow_empty=True,
        help_text="Emergency contact information (optional)"
    )
    
    # Optional user verification/override fields
    phone_number = serializers.CharField(
        required=False,
        allow_blank=True,
        help_text="Phone number for verification (optional). If provided, will be used instead of authenticated user's phone."
    )
    username = serializers.CharField(
        required=False,
        allow_blank=True,
        help_text="Username for verification (optional). If provided, must match authenticated user."
    )
    
    # Optional fields
    notes = serializers.CharField(required=False, allow_blank=True, help_text="Order notes")
    customer_type = serializers.ChoiceField(
        choices=['INDIVIDUAL', 'BUSINESS', 'AGENCY', 'CORPORATE', 'GROUP'],
        default='INDIVIDUAL',
        required=False,
        help_text="Type of customer"
    )
    tax_amount = serializers.DecimalField(
        max_digits=12, 
        decimal_places=2, 
        default=Decimal('0.00'), 
        required=False, 
        help_text="Tax amount"
    )
    service_fee = serializers.DecimalField(
        max_digits=12, 
        decimal_places=2, 
        default=Decimal('0.00'), 
        required=False, 
        help_text="Service fee"
    )
    hotel_total_price = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        required=False,
        allow_null=True,
        help_text="Total hotel price from session (price_pernight * nights). If provided, will be used instead of recalculating."
    )
    
    def validate(self, data):
        """Validate tour order data"""
        from tour.models import TourPackage, Departure, HotelOption, FlightOption, HotelOptionRoomType
        import jdatetime
        
        # Validate package exists
        try:
            package = TourPackage.objects.get(id=data['package_id'])
            data['package'] = package
        except TourPackage.DoesNotExist:
            raise serializers.ValidationError({"package_id": "Tour package not found."})
        
        # Validate departure exists and belongs to package
        try:
            departure = Departure.objects.get(id=data['departure_id'], flight_option__package=package)
            data['departure'] = departure
        except Departure.DoesNotExist:
            raise serializers.ValidationError({"departure_id": "Departure not found for this package."})
        
        # Validate hotel option exists
        try:
            hotel_option = HotelOption.objects.select_related(
                'hotel', 'stop', 'stop__package'
            ).prefetch_related('room_types').get(id=data['hotel_option_id'])
            
            # Verify hotel option belongs to a stop in this package
            if hotel_option.stop.package != package:
                raise serializers.ValidationError({
                    "hotel_option_id": "Hotel option does not belong to this tour package."
                })
            
            data['hotel_option'] = hotel_option
        except HotelOption.DoesNotExist:
            raise serializers.ValidationError({"hotel_option_id": "Hotel option not found."})
        
        # Validate room types array
        if not data.get('room_types'):
            raise serializers.ValidationError({
                "room_types": "At least one room type is required."
            })
        
        validated_room_types = []
        total_rooms_count = 0
        
        for idx, room_type_data in enumerate(data['room_types']):
            if not isinstance(room_type_data, dict):
                raise serializers.ValidationError({
                    "room_types": f"Room type at index {idx} must be an object."
                })
            
            room_type_id = room_type_data.get('hotel_option_room_type_id')
            count = room_type_data.get('count')
            
            if not room_type_id:
                raise serializers.ValidationError({
                    "room_types": f"Room type at index {idx} is missing 'hotel_option_room_type_id'."
                })
            
            if not count or count < 1:
                raise serializers.ValidationError({
                    "room_types": f"Room type at index {idx} must have 'count' >= 1."
                })
            
            try:
                hotel_option_room_type = HotelOptionRoomType.objects.select_related(
                    'hotel_option', 'room_type'
                ).get(id=room_type_id, hotel_option=hotel_option)
                
                validated_room_types.append({
                    'hotel_option_room_type': hotel_option_room_type,
                    'count': count,
                    'name': room_type_data.get('name'),
                    'bed_configuration': room_type_data.get('bed_configuration')
                })
                total_rooms_count += count
            except HotelOptionRoomType.DoesNotExist:
                raise serializers.ValidationError({
                    "room_types": f"Room type at index {idx}: Hotel option room type with id {room_type_id} not found or does not belong to the specified hotel option."
                })
        
        data['validated_room_types'] = validated_room_types
        data['total_rooms_count'] = total_rooms_count
        
        # Validate flight options
        flight_options = []
        for flight_id in data['flight_option_ids']:
            try:
                flight_option = FlightOption.objects.select_related('package').prefetch_related('routes').get(id=flight_id)
                # Verify flight option belongs to this package
                if flight_option.package != package:
                    raise serializers.ValidationError({
                        "flight_option_ids": f"Flight option {flight_id} does not belong to this tour package."
                    })
                flight_options.append(flight_option)
            except FlightOption.DoesNotExist:
                raise serializers.ValidationError({
                    "flight_option_ids": f"Flight option {flight_id} not found."
                })
        data['flight_options'] = flight_options
        
        # Validate passengers
        if not data.get('passengers'):
            raise serializers.ValidationError({"passengers": "At least one passenger is required."})
        
        # Validate each passenger has required fields
        required_passenger_fields = [
            'first_name_en', 'last_name_en', 'first_name_fa', 'last_name_fa',
            'date_of_birth', 'gender', 'country_of_birth',
            'passport_number', 'passport_expiry_date', 'passport_issuing_country',
            'national_id_number'
        ]
        
        for idx, passenger in enumerate(data.get('passengers', [])):
            missing_fields = [field for field in required_passenger_fields if not passenger.get(field)]
            if missing_fields:
                raise serializers.ValidationError({
                    "passengers": f"Passenger {idx + 1} is missing required fields: {', '.join(missing_fields)}"
                })
            
            # Validate gender
            if passenger.get('gender') not in ['MALE', 'FEMALE', 'M', 'F', 'آقا', 'خانم']:
                raise serializers.ValidationError({
                    "passengers": f"Passenger {idx + 1} has invalid gender. Must be MALE/FEMALE or M/F or آقا/خانم"
                })
            
            # Validate date formats
            from datetime import datetime
            try:
                datetime.strptime(passenger.get('date_of_birth'), '%Y-%m-%d')
            except (ValueError, TypeError):
                raise serializers.ValidationError({
                    "passengers": f"Passenger {idx + 1} has invalid date_of_birth format. Use YYYY-MM-DD"
                })
            
            try:
                datetime.strptime(passenger.get('passport_expiry_date'), '%Y-%m-%d')
            except (ValueError, TypeError):
                raise serializers.ValidationError({
                    "passengers": f"Passenger {idx + 1} has invalid passport_expiry_date format. Use YYYY-MM-DD"
                })
        
        # Validate user verification fields if provided
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            user = request.user
            
            # If username provided, verify it matches authenticated user
            if data.get('username'):
                if data['username'] != user.username:
                    raise serializers.ValidationError({
                        "username": "Username does not match authenticated user."
                    })
            
            # If phone_number provided, verify it matches authenticated user (optional verification)
            if data.get('phone_number'):
                if str(user.phone_number) != str(data['phone_number']):
                    # Allow override but log it
                    pass  # We'll use the provided phone_number
        
        # Calculate dates from departure
        # Check if departure has valid Jalali dates
        dep_date_str = departure.departure_date_jalali
        ret_date_str = departure.return_date_jalali
        
        # Check for None, empty string, or whitespace-only
        if not dep_date_str or (isinstance(dep_date_str, str) and not dep_date_str.strip()):
            raise serializers.ValidationError({
                "departure_id": f"Departure {departure.id} has empty or missing departure_date_jalali. "
                f"Current value: '{dep_date_str}' (type: {type(dep_date_str).__name__})"
            })
        
        if not ret_date_str or (isinstance(ret_date_str, str) and not ret_date_str.strip()):
            raise serializers.ValidationError({
                "departure_id": f"Departure {departure.id} has empty or missing return_date_jalali. "
                f"Current value: '{ret_date_str}' (type: {type(ret_date_str).__name__})"
            })
        
        try:
            # Parse Jalali dates - ensure they're strings
            dep_date_str = str(dep_date_str).strip()
            ret_date_str = str(ret_date_str).strip()
            
            dep_parts = dep_date_str.split('-')
            ret_parts = ret_date_str.split('-')
            
            if len(dep_parts) != 3:
                raise serializers.ValidationError({
                    "departure_id": f"Invalid departure_date_jalali format: '{dep_date_str}' (split into {len(dep_parts)} parts: {dep_parts}). "
                    "Expected format: YYYY-MM-DD (Jalali calendar, e.g., 1404-09-10)"
                })
            
            if len(ret_parts) != 3:
                raise serializers.ValidationError({
                    "departure_id": f"Invalid return_date_jalali format: '{ret_date_str}' (split into {len(ret_parts)} parts: {ret_parts}). "
                    "Expected format: YYYY-MM-DD (Jalali calendar, e.g., 1404-09-16)"
                })
            
            # Convert to integers and create Jalali date objects
            dep_year, dep_month, dep_day = int(dep_parts[0]), int(dep_parts[1]), int(dep_parts[2])
            ret_year, ret_month, ret_day = int(ret_parts[0]), int(ret_parts[1]), int(ret_parts[2])
            
            # Validate Jalali date ranges
            if dep_year < 1300 or dep_year > 1500:
                raise serializers.ValidationError({
                    "departure_id": f"Invalid Jalali year in departure_date_jalali: {dep_year}. "
                    "Year must be between 1300 and 1500."
                })
            
            if ret_year < 1300 or ret_year > 1500:
                raise serializers.ValidationError({
                    "departure_id": f"Invalid Jalali year in return_date_jalali: {ret_year}. "
                    "Year must be between 1300 and 1500."
                })
            
            if dep_month < 1 or dep_month > 12:
                raise serializers.ValidationError({
                    "departure_id": f"Invalid Jalali month in departure_date_jalali: {dep_month}. "
                    "Month must be between 1 and 12."
                })
            
            if ret_month < 1 or ret_month > 12:
                raise serializers.ValidationError({
                    "departure_id": f"Invalid Jalali month in return_date_jalali: {ret_month}. "
                    "Month must be between 1 and 12."
                })
            
            # Create Jalali date objects and convert to Gregorian
            try:
                dep_jalali = jdatetime.date(dep_year, dep_month, dep_day)
            except ValueError as e:
                raise serializers.ValidationError({
                    "departure_id": f"Invalid Jalali date for departure_date_jalali: '{dep_date_str}' "
                    f"(parsed as year={dep_year}, month={dep_month}, day={dep_day}). "
                    f"jdatetime error: {str(e)}. "
                    f"Please check that the date is valid (e.g., day 32 doesn't exist, month 13 doesn't exist, "
                    f"or the day doesn't exist for that month/year combination)."
                })
            
            try:
                ret_jalali = jdatetime.date(ret_year, ret_month, ret_day)
            except ValueError as e:
                raise serializers.ValidationError({
                    "departure_id": f"Invalid Jalali date for return_date_jalali: '{ret_date_str}' "
                    f"(parsed as year={ret_year}, month={ret_month}, day={ret_day}). "
                    f"jdatetime error: {str(e)}. "
                    f"Please check that the date is valid (e.g., day 32 doesn't exist, month 13 doesn't exist, "
                    f"or the day doesn't exist for that month/year combination)."
                })
            
            # Convert to Gregorian dates
            # Note: togregorian() already returns a datetime.date object, no need to call .date()
            try:
                data['check_in_date'] = dep_jalali.togregorian()
                data['check_out_date'] = ret_jalali.togregorian()
            except Exception as e:
                raise serializers.ValidationError({
                    "departure_id": f"Error converting Jalali dates to Gregorian: {str(e)}. "
                    f"Departure dates: departure_date_jalali='{dep_date_str}', "
                    f"return_date_jalali='{ret_date_str}'"
                })
            
        except ValueError as e:
            raise serializers.ValidationError({
                "departure_id": f"Invalid Jalali date format or value. Error: {str(e)}. "
                f"Departure dates: departure_date_jalali='{departure.departure_date_jalali}', "
                f"return_date_jalali='{departure.return_date_jalali}'. "
                "Expected format: YYYY-MM-DD (Jalali calendar, e.g., 1404-09-10)"
            })
        except AttributeError as e:
            raise serializers.ValidationError({
                "departure_id": f"Departure object is missing required date fields. Error: {str(e)}"
            })
        except Exception as e:
            raise serializers.ValidationError({
                "departure_id": f"Error processing departure dates: {str(e)}. "
                f"Departure dates: departure_date_jalali='{departure.departure_date_jalali}', "
                f"return_date_jalali='{departure.return_date_jalali}'"
            })
        
        return data
    
    def create(self, validated_data):
        """Create order from tour app data"""
        from tour.models import TourPackage, Departure, HotelOption, FlightOption
        import jdatetime
        
        user = self.context['request'].user
        package = validated_data['package']
        departure = validated_data['departure']
        hotel_option = validated_data['hotel_option']
        validated_room_types = validated_data['validated_room_types']
        total_rooms_count = validated_data['total_rooms_count']
        flight_options = validated_data['flight_options']
        rooms = validated_data['rooms']
        passengers = validated_data['passengers']
        
        # Get contact info from authenticated user
        # Use provided phone_number if given, otherwise use user's phone_number
        user_phone = validated_data.get('phone_number') or str(user.phone_number) if hasattr(user, 'phone_number') else ''
        
        contact_info = {
            'name': user.get_full_name() or user.username,
            'email': user.email or '',
            'phone': user_phone,
            'address': getattr(user, 'address', '') or ''
        }
        
        # Calculate hotel price from all room types
        nights = (validated_data['check_out_date'] - validated_data['check_in_date']).days
        
        # Use provided hotel_total_price from session if available, otherwise calculate
        if validated_data.get('hotel_total_price') is not None:
            # Use the total_price from session (price_pernight * nights)
            hotel_total_price = Decimal(str(validated_data['hotel_total_price']))
        else:
            # Calculate base price from all room types
            hotel_total_price = Decimal('0')
            for room_type_data in validated_room_types:
                hotel_option_room_type = room_type_data['hotel_option_room_type']
                count = room_type_data['count']
                # Base price: count * base_price_irr * nights
                room_type_base_price = Decimal(str(hotel_option_room_type.base_price_irr)) * Decimal(str(count)) * Decimal(str(nights))
                hotel_total_price += room_type_base_price
            
            # Calculate additional costs for children
            for room in rooms:
                adults = room.get('adults', 0)
                children = room.get('children', [])
                children_without_bed = room.get('children_without_bed', 0)
                
                # Add children with bed pricing
                for child in children:
                    if child.get('age', 0) >= 2:
                        hotel_total_price += Decimal(str(hotel_option.child_with_bed_irr * nights))
                
                # Add children without bed pricing
                hotel_total_price += Decimal(str(hotel_option.child_without_bed_irr * children_without_bed * nights))
                
                # Add infant pricing
                for child in children:
                    if child.get('age', 0) < 2:
                        hotel_total_price += Decimal(str(hotel_option.infant_irr * nights))
        
        # Flight options no longer have prices
        flight_total_price = Decimal('0')
        
        # Calculate room type prices first to get the actual hotel total
        # We need to map rooms to room types and calculate price for each room type
        # Since we don't have explicit mapping, we'll distribute rooms proportionally
        room_type_calculations = []
        room_index = 0
        actual_hotel_total_price = Decimal('0')
        
        for room_type_data in validated_room_types:
            hotel_option_room_type = room_type_data['hotel_option_room_type']
            count = room_type_data['count']
            
            # Calculate price for rooms of this type
            adults_in_this_type = 0
            children_with_bed_in_this_type = 0
            children_without_bed_in_this_type = 0
            infants_in_this_type = 0
            
            # Distribute rooms to this room type based on count
            for i in range(count):
                if room_index < len(rooms):
                    room = rooms[room_index]
                    adults = room.get('adults', 0)
                    children = room.get('children', [])
                    children_without_bed = room.get('children_without_bed', 0)
                    
                    # Count adults
                    adults_in_this_type += adults
                    
                    # Count children with bed (age >= 2)
                    children_with_bed = [c for c in children if c.get('age', 0) >= 2]
                    children_with_bed_in_this_type += len(children_with_bed)
                    
                    # Count children without bed
                    children_without_bed_in_this_type += children_without_bed
                    
                    # Count infants (age < 2)
                    infants = [c for c in children if c.get('age', 0) < 2]
                    infants_in_this_type += len(infants)
                    
                    room_index += 1
            
            # Calculate price for this room type:
            # Base price: base_price_irr * adults * nights
            base_price = Decimal(str(hotel_option_room_type.base_price_irr)) * Decimal(str(adults_in_this_type)) * Decimal(str(nights))
            
            # Children with bed pricing
            children_with_bed_price = Decimal(str(hotel_option.child_with_bed_irr)) * Decimal(str(children_with_bed_in_this_type)) * Decimal(str(nights))
            
            # Children without bed pricing
            children_without_bed_price = Decimal(str(hotel_option.child_without_bed_irr)) * Decimal(str(children_without_bed_in_this_type)) * Decimal(str(nights))
            
            # Infant pricing
            infant_price = Decimal(str(hotel_option.infant_irr)) * Decimal(str(infants_in_this_type)) * Decimal(str(nights))
            
            # Total price for this room type
            room_type_total_price = base_price + children_with_bed_price + children_without_bed_price + infant_price
            actual_hotel_total_price += room_type_total_price
            
            # Unit price is base_price_irr per adult per night
            # For display purposes, we'll use the base_price_irr as unit_price
            unit_price = Decimal(str(hotel_option_room_type.base_price_irr))
            
            # Store calculation for later use
            room_type_calculations.append({
                'hotel_option_room_type': hotel_option_room_type,
                'count': count,
                'unit_price': unit_price,
                'total_price': room_type_total_price
            })
        
        # Use the actual calculated hotel total price (sum of room type prices)
        # instead of the provided hotel_total_price
        final_hotel_total_price = actual_hotel_total_price
        
        # Create order with correct totals
        order = Order.objects.create(
            user=user,
            tour_package=package,
            departure=departure,
            customer_name=contact_info['name'],
            customer_email=contact_info['email'],
            customer_phone=contact_info['phone'],
            customer_type=validated_data.get('customer_type', 'INDIVIDUAL'),
            status='PENDING',
            payment_status='PENDING',
            check_in_date=validated_data['check_in_date'],
            check_out_date=validated_data['check_out_date'],
            departure_date=validated_data['check_in_date'],
            passengers=passengers,
            contact_info=contact_info,
            emergency_contact=validated_data.get('emergency_contact', {}),
            notes=validated_data.get('notes', ''),
            tax_amount=validated_data.get('tax_amount', Decimal('0.00')),
            service_fee=validated_data.get('service_fee', Decimal('0.00')),
            subtotal=final_hotel_total_price + flight_total_price,
            total_amount=final_hotel_total_price + flight_total_price + validated_data.get('tax_amount', Decimal('0.00')) + validated_data.get('service_fee', Decimal('0.00')),
            metadata={
                'source': 'tour_app',
                'package_id': package.id,
                'departure_id': departure.id,
            }
        )
        
        # Create hotel item with correct total price
        total_adults = sum(room.get('adults', 0) for room in rooms)
        total_children = sum(len(room.get('children', [])) for room in rooms) + sum(room.get('children_without_bed', 0) for room in rooms)
        
        hotel_item = OrderHotelItem.objects.create(
            order=order,
            tour_hotel_option=hotel_option,
            check_in_date=validated_data['check_in_date'],
            check_out_date=validated_data['check_out_date'],
            rooms_count=total_rooms_count,
            guests_count=total_adults + total_children,
            nights_count=nights,
            total_price=final_hotel_total_price,
            guest_names=[f"{p.get('first_name_en', '')} {p.get('last_name_en', '')}".strip() for p in passengers],
            special_requests=validated_data.get('notes', '')
        )
        
        # Create room type entries using pre-calculated prices
        for room_type_calc in room_type_calculations:
            OrderHotelRoomType.objects.create(
                hotel_item=hotel_item,
                hotel_option_room_type=room_type_calc['hotel_option_room_type'],
                count=room_type_calc['count'],
                unit_price=room_type_calc['unit_price'],
                total_price=room_type_calc['total_price']
            )
        
        # Create flight items
        for flight_option in flight_options:
            # Use order departure date (flight options no longer have dates)
            flight_departure_date = validated_data['check_in_date']
            
            OrderFlightItem.objects.create(
                order=order,
                tour_flight_option=flight_option,
                departure_date=flight_departure_date,
                passengers_count=len(passengers),
                unit_price=Decimal('0'),  # Flight options no longer have prices
                total_price=Decimal('0'),  # Flight options no longer have prices
                passenger_names=[f"{p.get('first_name_en', '')} {p.get('last_name_en', '')}".strip() for p in passengers],
                seat_preferences=[],
                special_requests=''
            )
        
        return order
