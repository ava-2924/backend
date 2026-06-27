from rest_framework import serializers
import jdatetime
from datetime import date


class FlightSearchSerializer(serializers.Serializer):
    """Serializer for flight search parameters"""
    origin = serializers.CharField(required=True, help_text="Origin city name")
    destination = serializers.CharField(required=True, help_text="Destination city name")
    departure_date = serializers.CharField(required=True, help_text="Departure date (YYYY-MM-DD, Jalali)")
    return_date = serializers.CharField(required=True, help_text="Return date (YYYY-MM-DD, Jalali)")
    adult_passengers = serializers.IntegerField(required=True, min_value=1)
    child_passengers = serializers.IntegerField(default=0, min_value=0)
    sort_by = serializers.ChoiceField(
        choices=['price_asc', 'price_desc'], 
        default='price_asc',
        required=False,
        help_text="Sort by price: price_asc (low to high), price_desc (high to low)"
    )
    
    def validate(self, data):
        """Validate and convert dates"""
        try:
            # Parse Jalali dates and convert to Gregorian
            departure_jalali = jdatetime.datetime.strptime(data['departure_date'], '%Y-%m-%d')
            return_jalali = jdatetime.datetime.strptime(data['return_date'], '%Y-%m-%d')
            
            # Convert to Gregorian dates
            departure_date_obj = departure_jalali.togregorian().date()
            return_date_obj = return_jalali.togregorian().date()
        except ValueError:
            raise serializers.ValidationError("Invalid date format. Use YYYY-MM-DD (Jalali calendar).")
        
        if departure_date_obj >= return_date_obj:
            raise serializers.ValidationError("Return date must be after departure date")
        
        # Check if dates are not in the past
        today = date.today()
        if departure_date_obj < today:
            raise serializers.ValidationError("Departure date cannot be in the past")
        
        # Store both original Jalali dates and converted Gregorian dates
        data['departure_date_gregorian'] = departure_date_obj
        data['return_date_gregorian'] = return_date_obj
        data['original_departure_date'] = data['departure_date']
        data['original_return_date'] = data['return_date']
        
        return data


class FlightSerializer(serializers.Serializer):
    """Serializer for flight information"""
    flight_id = serializers.IntegerField()
    flight_number = serializers.CharField()
    airline_name = serializers.CharField()
    airline_code = serializers.CharField()
    origin = serializers.CharField()
    destination = serializers.CharField()
    departure_time = serializers.TimeField()
    arrival_time = serializers.TimeField()
    duration_minutes = serializers.IntegerField()
    date = serializers.DateField()
    price_per_seat = serializers.DecimalField(max_digits=10, decimal_places=2)
    available_seats = serializers.IntegerField()
    provider_name = serializers.CharField()
    currency = serializers.CharField()


class FlightCombinationSerializer(serializers.Serializer):
    """Serializer for a round-trip flight combination"""
    outbound_flight = FlightSerializer()
    return_flight = FlightSerializer()
    total_price = serializers.DecimalField(max_digits=10, decimal_places=2)
    price_breakdown = serializers.DictField()
