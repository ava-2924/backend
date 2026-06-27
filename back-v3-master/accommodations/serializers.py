from rest_framework import serializers
import jdatetime
from .models import Hotel, HotelRoomType, Amenity, RoomAvailability

class AmenitySerializer(serializers.ModelSerializer):
    class Meta:
        model = Amenity
        fields = ['id', 'name', 'category', 'icon']

class HotelRoomTypeSerializer(serializers.ModelSerializer):
    hotel_name = serializers.CharField(source='hotel.name')
    name = serializers.CharField(source='room_type.name')
    capacity = serializers.IntegerField(source='room_type.capacity')
    bed_configuration = serializers.CharField(source='room_type.bed_configuration')
    available_rooms = serializers.SerializerMethodField()

    class Meta:
        model = HotelRoomType
        fields = ['id', 'name', 'capacity', 'bed_configuration', 'total_rooms', 'available_rooms', 'hotel_name']

    def get_available_rooms(self, obj):
        check_in = self.context.get('check_in')
        check_out = self.context.get('check_out')
        if not check_in or not check_out:
            return obj.total_rooms  # Fallback to total_rooms if dates not provided
        try:
            availabilities = RoomAvailability.objects.filter(
                hotel_room_type=obj,
                start_date__lte=check_out,
                end_date__gte=check_in,
                available_rooms__gt=0
            )
            if availabilities.exists():
                return min(avail.available_rooms for avail in availabilities)
            return 0
        except Exception:
            return 0

class HotelSerializer(serializers.ModelSerializer):
    city = serializers.CharField(source='city.name')
    neighborhood = serializers.CharField(source='neighborhood.name', allow_null=True)
    chain = serializers.CharField(source='chain.name', allow_null=True)
    image_url = serializers.SerializerMethodField()
    amenities = AmenitySerializer(many=True)

    class Meta:
        model = Hotel
        fields = ['id', 'name', 'city', 'neighborhood', 'address', 'stars', 'star_display', 'chain', 'image_url', 'amenities', 'created_at', 'updated_at']

    def get_image_url(self, obj):
        primary_image = obj.primary_image
        return primary_image.image.url if primary_image else None

class HotelSearchSerializer(serializers.Serializer):
    destination = serializers.CharField(required=True)
    departure_date = serializers.CharField(required=False, allow_blank=True)
    exit_date = serializers.CharField(required=False, allow_blank=True)
    rooms = serializers.IntegerField(required=True, min_value=1)
    adult_guests = serializers.IntegerField(required=True, min_value=1)
    children_guests = serializers.IntegerField(default=0, min_value=0)
    amenities = serializers.CharField(required=False, allow_blank=True)
    min_rating = serializers.FloatField(default=0, min_value=0)
    max_price = serializers.FloatField(required=False, allow_null=True)
    neighborhoods = serializers.CharField(required=False, allow_blank=True)
    page = serializers.IntegerField(default=1, min_value=1)

    def validate(self, data):
        departure_date = data.get('departure_date')
        exit_date = data.get('exit_date')
        
        # If both dates are provided, validate them
        if departure_date and exit_date:
            try:
                # Parse Jalali dates and convert to Gregorian
                departure_jalali = jdatetime.datetime.strptime(departure_date, '%Y-%m-%d')
                exit_jalali = jdatetime.datetime.strptime(exit_date, '%Y-%m-%d')
                
                # Convert to Gregorian dates
                departure_date_obj = departure_jalali.togregorian().date()
                exit_date_obj = exit_jalali.togregorian().date()
            except ValueError:
                raise serializers.ValidationError("Invalid date format. Use YYYY-MM-DD (Jalali calendar).")
            
            if departure_date_obj >= exit_date_obj:
                raise serializers.ValidationError("Check-out date must be after check-in date")
            
            data['departure_date'] = departure_date_obj
            data['exit_date'] = exit_date_obj
        elif departure_date or exit_date:
            # If only one date is provided, it's an error
            raise serializers.ValidationError("Both check-in and check-out dates must be provided together, or both can be empty.")
        else:
            # Both dates are empty, which is allowed
            data['departure_date'] = None
            data['exit_date'] = None
        
        return data

class HotelRoomTypeAvailabilitySerializer(serializers.Serializer):
    check_in = serializers.CharField(required=True)
    check_out = serializers.CharField(required=True)

    def validate(self, data):
        # Normalize date format to ensure YYYY-MM-DD
        def normalize_date(date_str):
            try:
                parts = date_str.strip().split('-')
                if len(parts) != 3:
                    raise ValueError
                year, month, day = parts
                # Add leading zeros
                month = month.zfill(2)
                day = day.zfill(2)
                return f"{year}-{month}-{day}"
            except ValueError:
                raise serializers.ValidationError("Invalid date format. Use YYYY-MM-DD (Jalali calendar).")

        try:
            check_in_str = normalize_date(data['check_in'])
            check_out_str = normalize_date(data['check_out'])
            
            # Parse Jalali dates and convert to Gregorian
            check_in_jalali = jdatetime.datetime.strptime(check_in_str, '%Y-%m-%d')
            check_out_jalali = jdatetime.datetime.strptime(check_out_str, '%Y-%m-%d')
            
            # Convert to Gregorian dates
            check_in = check_in_jalali.togregorian().date()
            check_out = check_out_jalali.togregorian().date()
        except ValueError:
            raise serializers.ValidationError("Invalid date format. Use YYYY-MM-DD (Jalali calendar).")
        
        if check_in >= check_out:
            raise serializers.ValidationError("Check-out date must be after check-in date")
        
        data['check_in'] = check_in
        data['check_out'] = check_out
        return data