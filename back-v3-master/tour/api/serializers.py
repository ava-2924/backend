from rest_framework import serializers


class TourAmenitiesQuerySerializer(serializers.Serializer):
    origin = serializers.CharField(
        required=True,
        help_text="Origin city filter (matches tour package origin cities).",
    )
    destination = serializers.CharField(
        required=True,
        help_text="Destination city filter.",
    )


class AmenitySerializer(serializers.Serializer):
    key = serializers.CharField()
    label = serializers.CharField()
    type = serializers.CharField()


class DepartureSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    package_id = serializers.IntegerField(allow_null=True)
    package_title = serializers.CharField()
    agency = serializers.CharField()
    departure_date_jalali = serializers.CharField()
    return_date_jalali = serializers.CharField()
    month = serializers.IntegerField(allow_null=True)
    seats_total = serializers.IntegerField()
    seats_booked = serializers.IntegerField()
    seats_available = serializers.IntegerField()
    departure_date_formatted = serializers.CharField(required=False, allow_null=True)
    return_date_formatted = serializers.CharField(required=False, allow_null=True)


class TimeRangeKeyValueSerializer(serializers.Serializer):
    key = serializers.CharField(help_text="Formatted Persian date (e.g., '10 آذر')")
    value = serializers.CharField(help_text="Jalali date string (e.g., '1404-09-10')")


class TimeRangeSerializer(serializers.Serializer):
    departure_date = TimeRangeKeyValueSerializer(help_text="Departure date with formatted key and Jalali value")
    return_date = TimeRangeKeyValueSerializer(help_text="Return date with formatted key and Jalali value")


class TourAmenitiesResponseSerializer(serializers.Serializer):
    amenities = serializers.ListField(child=AmenitySerializer())
    providers = serializers.ListField(child=serializers.CharField())
    durations = serializers.ListField(child=serializers.IntegerField(), help_text="List of available tour package durations (total nights) for the given origin and destination")


class ChildSerializer(serializers.Serializer):
    age = serializers.IntegerField(min_value=0, max_value=12, help_text="Child age must be between 0 and 12")


class RoomSerializer(serializers.Serializer):
    adults = serializers.IntegerField(min_value=1, max_value=4, help_text="Number of adults per room (maximum 4)")
    children = serializers.ListField(
        child=ChildSerializer(), 
        required=False,
        allow_empty=True, 
        default=list,
        max_length=2, 
        help_text="List of children per room (maximum 2 children, optional)"
    )
    
    def validate(self, data):
        """Validate room constraints"""
        adults = data.get('adults', 0)
        children = data.get('children', [])
        
        # Validate adults per room (max 4)
        if adults > 4:
            raise serializers.ValidationError({
                'adults': 'Maximum 4 adults allowed per room.'
            })
        
        # Validate children per room (max 2)
        if len(children) > 2:
            raise serializers.ValidationError({
                'children': 'Maximum 2 children allowed per room.'
            })
        
        return data


class TimeRangeInputSerializer(serializers.Serializer):
    departure_date = serializers.CharField(help_text="Jalali date in YYYY-MM-DD format (e.g., '1404-09-10')")
    end_date = serializers.CharField(help_text="Jalali date in YYYY-MM-DD format (e.g., '1404-09-16')")


class TourHotelSearchRequestSerializer(serializers.Serializer):
    origin = serializers.CharField(required=True, help_text="Origin city name")
    destination = serializers.CharField(required=True, help_text="Destination city name")
    departure_date = serializers.CharField(required=True, help_text="Departure date in Jalali format YYYY-MM-DD (e.g., '1404-09-10')")
    rooms = serializers.ListField(child=RoomSerializer(), min_length=1, max_length=6, help_text="List of rooms with adults and children (maximum 6 rooms)")
    agency_services = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        allow_empty=True,
        help_text="List of agency service slugs/keys to filter by (e.g., ['official-tour-guide', 'airport-transfer'])"
    )
    providers = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        allow_empty=True,
        help_text="List of provider/agency names to filter by (e.g., ['آژانس مسافرتی چکاوک'])"
    )
    durations = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        allow_empty=True,
        help_text="List of duration keys to filter by (e.g., ['3', '4'] for 3 nights, 4 nights)"
    )
    meal_plans = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        allow_empty=True,
        help_text="List of meal plan keys to filter by (e.g., ['BB', 'HB'] for breakfast, half board)"
    )
    min_rating = serializers.IntegerField(required=False, min_value=0, max_value=5, default=0, help_text="Minimum star rating")
    min_price = serializers.IntegerField(required=False, min_value=0, allow_null=True, help_text="Minimum price per night filter")
    max_price = serializers.IntegerField(required=False, min_value=0, allow_null=True, help_text="Maximum price per night filter")
    sort_by = serializers.ChoiceField(choices=['low_to_high', 'high_to_low', 'popularrating'], required=False, default='low_to_high', help_text="Sort order: 'low_to_high' or 'high_to_low' for price, 'popularrating' for review rating")
    
    def validate(self, data):
        """Validate total guests across all rooms and price range"""
        rooms = data.get('rooms', [])
        
        # Validate maximum number of rooms (max 6)
        if len(rooms) > 6:
            raise serializers.ValidationError({
                'rooms': 'Maximum 6 rooms allowed per booking.'
            })
        
        # Calculate total adults and children
        total_adults = sum(room.get('adults', 0) for room in rooms)
        total_children = sum(len(room.get('children', [])) for room in rooms)
        total_guests = total_adults + total_children
        
        # Validate total guests (max 10)
        if total_guests > 10:
            raise serializers.ValidationError({
                'rooms': f'Total number of guests (adults + children) cannot exceed 10. Current total: {total_guests}'
            })
        
        # Validate price range
        min_price = data.get('min_price')
        max_price = data.get('max_price')
        if min_price is not None and max_price is not None:
            if min_price > max_price:
                raise serializers.ValidationError({
                    'min_price': 'Minimum price cannot be greater than maximum price.'
                })
        
        return data


class ExternalReviewSerializer(serializers.Serializer):
    site_name = serializers.CharField()
    rating = serializers.FloatField()
    review_count = serializers.IntegerField()


class ExternalRatingsSerializer(serializers.Serializer):
    average_rating = serializers.FloatField(allow_null=True)
    total_sites = serializers.IntegerField()
    total_review_count = serializers.IntegerField()
    reviews = ExternalReviewSerializer(many=True)


class SEOSerializer(serializers.Serializer):
    title = serializers.CharField()
    description = serializers.CharField()
    keywords = serializers.ListField(child=serializers.CharField())


class TotalPriceSerializer(serializers.Serializer):
    base_price = serializers.IntegerField()
    price_per_night = serializers.IntegerField()
    nights = serializers.IntegerField()
    rooms = serializers.IntegerField()
    adults = serializers.IntegerField()
    children = serializers.IntegerField()
    currency = serializers.CharField()


class AgencyServiceSerializer(serializers.Serializer):
    name = serializers.CharField()


class HotelAmenitySerializer(serializers.Serializer):
    name = serializers.CharField(help_text="Amenity name")
    english_name = serializers.CharField(help_text="English identifier for the amenity")
    category = serializers.CharField(allow_null=True, allow_blank=True, help_text="Amenity category")
    icon = serializers.CharField(allow_null=True, allow_blank=True, help_text="Icon class for the amenity")


class HotelSearchResultSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    city = serializers.CharField()
    city_slug = serializers.CharField(help_text="Slug of the hotel's city")
    stars = serializers.IntegerField()
    primary_image = serializers.URLField(allow_null=True)
    images = serializers.ListField(child=serializers.URLField())
    external_ratings = ExternalRatingsSerializer()
    tags = serializers.ListField(child=serializers.CharField())
    amenities = serializers.ListField(child=serializers.CharField(), help_text="List of amenity names for this hotel")
    seo = SEOSerializer()
    sponsored = serializers.BooleanField()
    refundable = serializers.BooleanField()
    lat = serializers.CharField(allow_null=True)
    lng = serializers.CharField(allow_null=True)
    currency = serializers.CharField()
    price_per_night = serializers.IntegerField()
    total_price = TotalPriceSerializer()
    providers = serializers.ListField(child=serializers.CharField())
    time_range = serializers.DictField(allow_null=True)
    agency_services = AgencyServiceSerializer(many=True, help_text="Agency services available for this hotel (services with show_in_hotel_search_api=True)")
    meal_plan = serializers.CharField(allow_null=True, help_text="Meal plan in Persian (e.g., 'صبحانه', 'نیمه پانسیون', 'تمام پانسیون', 'همه چیز شامل', 'فقط اتاق')")


class PaginationSerializer(serializers.Serializer):
    current_page = serializers.IntegerField()
    total_pages = serializers.IntegerField()
    total_hotels = serializers.IntegerField()
    has_next = serializers.BooleanField()
    has_previous = serializers.BooleanField()
    next_page = serializers.IntegerField(allow_null=True)
    previous_page = serializers.IntegerField(allow_null=True)


class FilterAmenitySerializer(serializers.Serializer):
    key = serializers.CharField(help_text="Amenity english_name (used for filtering)")
    value = serializers.CharField(help_text="Amenity name (localized label)")


class KeyValueSerializer(serializers.Serializer):
    key = serializers.CharField(help_text="Key identifier")
    value = serializers.CharField(help_text="Display value")


class PriceRangeSerializer(serializers.Serializer):
    min = serializers.IntegerField(help_text="Minimum price per night in filtered results")
    max = serializers.IntegerField(help_text="Maximum price per night in filtered results")


class FiltersSerializer(serializers.Serializer):
    providers = serializers.ListField(
        child=KeyValueSerializer(),
        help_text="List of available agency/provider names as key-value pairs in filtered results"
    )
    agency_services = serializers.ListField(
        child=KeyValueSerializer(),
        help_text="List of available agency services as key-value pairs (key=service name key, value=service name) from tour packages"
    )
    durations = serializers.ListField(
        child=KeyValueSerializer(),
        help_text="List of available tour package durations as key-value pairs (key=duration number, value=formatted string like '3 شب') for the given origin/destination/departure_date"
    )
    meal_plans = serializers.ListField(
        child=KeyValueSerializer(),
        help_text="List of available meal plans as key-value pairs (key=meal code like 'BB', value=Persian name like 'صبحانه')"
    )
    price_range = PriceRangeSerializer(
        help_text="Price range (min/max) based on filtered results"
    )
    sort_by = serializers.ListField(
        child=KeyValueSerializer(),
        help_text="List of available sort options as key-value pairs (key=sort code like 'low_to_high', value=Persian name like 'کم به زیاد')"
    )


class TourHotelSearchResponseSerializer(serializers.Serializer):
    results = HotelSearchResultSerializer(many=True)
    pagination = PaginationSerializer()
    filters = FiltersSerializer(help_text="Dynamic filters based on current search results. These update as filters are applied.")
    sort_by = serializers.CharField(help_text="The sort order applied to the results (e.g., 'low_to_high', 'high_to_low', 'popularrating')")


class HotelOptionSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    package = serializers.CharField()
    agency = serializers.CharField()
    destination = serializers.CharField()
    stop_order = serializers.IntegerField()
    nights = serializers.IntegerField()
    hotel_name = serializers.CharField()
    star_rating = serializers.IntegerField()
    room_type = serializers.CharField()
    board_basis = serializers.CharField()
    base_price_irr = serializers.IntegerField()
    child_extra_irr = serializers.IntegerField()


class TourHotelSearchResponseSerializer(serializers.Serializer):
    hotels = HotelOptionSerializer(many=True)


class HotelRoomsRequestSerializer(serializers.Serializer):
    hotel_ids = serializers.ListField(
        child=serializers.IntegerField(), 
        min_length=1, 
        help_text="List of hotel option IDs to search for room options (these are hotel option IDs, not hotel IDs)."
    )
    rooms = serializers.ListField(child=RoomSerializer(), min_length=1, max_length=6, help_text="List of rooms with adults and children (maximum 6 rooms)")
    
    def validate(self, data):
        """Validate total guests across all rooms"""
        rooms = data.get('rooms', [])
        
        # Validate maximum number of rooms (max 6)
        if len(rooms) > 6:
            raise serializers.ValidationError({
                'rooms': 'Maximum 6 rooms allowed per booking.'
            })
        
        # Calculate total adults and children
        total_adults = sum(room.get('adults', 0) for room in rooms)
        total_children = sum(len(room.get('children', [])) for room in rooms)
        total_guests = total_adults + total_children
        
        # Validate total guests (max 10)
        if total_guests > 10:
            raise serializers.ValidationError({
                'rooms': f'Total number of guests (adults + children) cannot exceed 10. Current total: {total_guests}'
            })
        
        return data


class RoomTypeDetailSerializer(serializers.Serializer):
    name = serializers.CharField()
    capacity = serializers.IntegerField()
    bed_configuration = serializers.CharField()
    room_amenities = serializers.DictField()


class RoomOptionSerializer(serializers.Serializer):
    hotel_option_id = serializers.IntegerField(help_text="Hotel option room type ID")
    package_id = serializers.IntegerField(allow_null=True, help_text="Tour package ID this room option belongs to")
    departure_id = serializers.IntegerField(allow_null=True, help_text="Departure ID this room option belongs to")
    room_type = RoomTypeDetailSerializer()
    price_pernight = serializers.IntegerField(help_text="Price of all passengers per night")
    total_price = serializers.IntegerField(help_text="Total price (price per night multiplied by duration nights)")
    message = serializers.CharField()


class HotelRoomsResponseSerializer(serializers.Serializer):
    room_options = RoomOptionSerializer(many=True)
