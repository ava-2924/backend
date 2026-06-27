from rest_framework import serializers
import jdatetime
from accommodations.models import Hotel, HotelRoomType, Amenity, RoomAvailability, HotelImage
from .models import ProviderHotelOffering

class AmenitySerializer(serializers.ModelSerializer):
    class Meta:
        model = Amenity
        fields = ['id', 'name', 'english_name', 'display_order']

class HotelRoomTypeSerializer(serializers.ModelSerializer):
    hotel_name = serializers.CharField(source='hotel.name')
    name = serializers.CharField(source='room_type.name')
    capacity = serializers.IntegerField(source='room_type.capacity')
    bed_configuration = serializers.CharField(source='room_type.bed_configuration')
    available_rooms = serializers.SerializerMethodField()
    price_per_night = serializers.SerializerMethodField()
    total_price = serializers.SerializerMethodField()
    provider_name = serializers.SerializerMethodField()
    provider_hotel_offering_id = serializers.SerializerMethodField()
    meal_plan = serializers.SerializerMethodField()
    refundable = serializers.SerializerMethodField()
    currency = serializers.SerializerMethodField()

    class Meta:
        model = HotelRoomType
        fields = ['id', 'name', 'capacity', 'bed_configuration', 'total_rooms', 'available_rooms', 'hotel_name', 'price_per_night', 'total_price', 'provider_name', 'provider_hotel_offering_id', 'meal_plan', 'refundable', 'currency']

    def get_available_rooms(self, obj):
        check_in = self.context.get('check_in')
        check_out = self.context.get('check_out')
        if not check_in or not check_out:
            return obj.total_rooms  # Fallback to total_rooms if dates not provided
        try:
            # Check availability through provider offerings
            offerings = ProviderHotelOffering.objects.filter(
                hotel=obj.hotel,
                room_type=obj.room_type,
                start_date__lte=check_out,
                end_date__gte=check_in,
                available_rooms__gt=0,
                is_active=True
            )
            if offerings.exists():
                return min(offering.available_rooms for offering in offerings)
            return 0
        except Exception:
            return 0

    def get_price_per_night(self, obj):
        check_in = self.context.get('check_in')
        check_out = self.context.get('check_out')
        if not check_in or not check_out:
            return None
        try:
            # Get price from provider offerings
            offering = ProviderHotelOffering.objects.filter(
                hotel=obj.hotel,
                room_type=obj.room_type,
                start_date__lte=check_out,
                end_date__gte=check_in,
                available_rooms__gt=0,
                is_active=True
            ).first()
            return float(offering.price_per_night) if offering else None
        except Exception:
            return None

    def get_provider_name(self, obj):
        check_in = self.context.get('check_in')
        check_out = self.context.get('check_out')
        if not check_in or not check_out:
            return None
        try:
            # Get provider name from offerings
            offering = ProviderHotelOffering.objects.filter(
                hotel=obj.hotel,
                room_type=obj.room_type,
                start_date__lte=check_out,
                end_date__gte=check_in,
                available_rooms__gt=0,
                is_active=True
            ).first()
            return offering.provider.name if offering else None
        except Exception:
            return None
    
    def get_total_price(self, obj):
        """Calculate total price for this room type based on dates and guests"""
        check_in = self.context.get('check_in')
        check_out = self.context.get('check_out')
        rooms_count = self.context.get('rooms_count', 1)
        adult_guests = self.context.get('adult_guests', 1)
        children_guests = self.context.get('children_guests', 0)
        
        if not check_in or not check_out:
            return None
        
        try:
            # Calculate number of nights
            nights = (check_out - check_in).days
            if nights <= 0:
                return None
            
            # Get offering for this room type
            offering = ProviderHotelOffering.objects.filter(
                hotel=obj.hotel,
                room_type=obj.room_type,
                start_date__lte=check_out,
                end_date__gte=check_in,
                available_rooms__gt=0,
                is_active=True
            ).first()
            
            if not offering:
                return None
            
            # Base price calculation: price_per_night * rooms * nights
            price_per_night = float(offering.price_per_night)
            base_price = price_per_night * rooms_count * nights
            
            return {
                'base_price': base_price,
                'price_per_night': price_per_night,
                'nights': nights,
                'rooms': rooms_count,
                'adults': adult_guests,
                'children': children_guests,
                'currency': offering.currency
            }
        except Exception:
            return None
    
    def get_provider_hotel_offering_id(self, obj):
        """Get the provider hotel offering ID for this room type"""
        check_in = self.context.get('check_in')
        check_out = self.context.get('check_out')
        if not check_in or not check_out:
            return None
        try:
            # Get offering for this room type
            offering = ProviderHotelOffering.objects.filter(
                hotel=obj.hotel,
                room_type=obj.room_type,
                start_date__lte=check_out,
                end_date__gte=check_in,
                available_rooms__gt=0,
                is_active=True
            ).first()
            return offering.id if offering else None
        except Exception:
            return None
    
    def get_meal_plan(self, obj):
        """Get meal plan from the provider offering (not available, return None)"""
        # Meal plan is not available in ProviderHotelOffering model
        return None
    
    def get_refundable(self, obj):
        """Get refundable status from the provider offering"""
        check_in = self.context.get('check_in')
        check_out = self.context.get('check_out')
        if not check_in or not check_out:
            return None
        try:
            offering = ProviderHotelOffering.objects.filter(
                hotel=obj.hotel,
                room_type=obj.room_type,
                start_date__lte=check_out,
                end_date__gte=check_in,
                available_rooms__gt=0,
                is_active=True
            ).first()
            return offering.refundable if offering else None
        except Exception:
            return None
    
    def get_currency(self, obj):
        """Get currency from the provider offering"""
        check_in = self.context.get('check_in')
        check_out = self.context.get('check_out')
        if not check_in or not check_out:
            return None
        try:
            offering = ProviderHotelOffering.objects.filter(
                hotel=obj.hotel,
                room_type=obj.room_type,
                start_date__lte=check_out,
                end_date__gte=check_in,
                available_rooms__gt=0,
                is_active=True
            ).first()
            return offering.currency if offering else None
        except Exception:
            return None

class HotelImageSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()
    
    class Meta:
        model = HotelImage
        fields = ['id', 'url', 'caption', 'alt_text', 'blurhash', 'is_primary', 'display_order']
    
    def get_url(self, obj):
        # Only return optimized URL if available, otherwise return original
        if obj.optimized_image:
            try:
                return obj.optimized_image.url
            except Exception as e:
                print(f"DEBUG: Error getting optimized image URL for image {obj.id}: {e}")
        elif obj.image:
            try:
                return obj.image.url
            except Exception as e:
                print(f"DEBUG: Error getting image URL for image {obj.id}: {e}")
        return None

class HotelSerializer(serializers.ModelSerializer):
    city = serializers.CharField(source='city.name')
    primary_image = serializers.SerializerMethodField()
    images = serializers.SerializerMethodField()
    amenities = serializers.SerializerMethodField()
    external_ratings = serializers.SerializerMethodField()
    tags = serializers.SerializerMethodField()
    seo = serializers.SerializerMethodField()
    sponsored = serializers.SerializerMethodField()
    refundable = serializers.SerializerMethodField()
    lat = serializers.DecimalField(source='latitude', max_digits=10, decimal_places=7, allow_null=True)
    lng = serializers.DecimalField(source='longitude', max_digits=10, decimal_places=7, allow_null=True)
    currency = serializers.SerializerMethodField()
    price_per_night = serializers.SerializerMethodField()
    total_price = serializers.SerializerMethodField()

    class Meta:
        model = Hotel
        fields = ['id', 'name', 'city', 'address', 'stars', 'primary_image', 'images', 'amenities', 'external_ratings', 'tags', 'seo', 'sponsored', 'refundable', 'lat', 'lng', 'currency', 'price_per_night', 'total_price', 'created_at', 'updated_at']

    def get_primary_image(self, obj):
        """Get the primary image with SEO data - only return optimized URL"""
        primary_image = obj.primary_image
        if primary_image and primary_image.image:
            try:
                # Only return optimized URL if available, otherwise return original
                image_url = None
                if primary_image.optimized_image:
                    image_url = primary_image.optimized_image.url
                elif primary_image.image:
                    image_url = primary_image.image.url
                
                if image_url:
                    return {
                        'id': primary_image.id,
                        'url': image_url,
                        'caption': primary_image.caption or '',
                        'alt_text': primary_image.alt_text or f"{obj.name} hotel image",
                        'blurhash': primary_image.blurhash or '',
                        'is_primary': primary_image.is_primary,
                        'display_order': primary_image.display_order
                    }
            except Exception as e:
                print(f"DEBUG: Error getting primary image for hotel {obj.id}: {e}")
                return None
        return None

    def get_images(self, obj):
        """Get up to 5 images for the hotel with SEO data"""
        images = obj.images.all()[:5]  # Limit to 5 images
        return HotelImageSerializer(images, many=True).data
    
    def get_amenities(self, obj):
        """Get hotel amenities as a simple list of names"""
        return list(obj.amenities.values_list('name', flat=True))

    def get_external_ratings(self, obj):
        """Get external ratings summary for the hotel without review URLs"""
        ratings = obj.external_rating_summary
        if ratings and 'reviews' in ratings:
            # Remove review_url from each review
            for review in ratings['reviews']:
                if 'review_url' in review:
                    del review['review_url']
        return ratings
    
    def get_tags(self, obj):
        """Get hotel tags as a list, fixing space-separated tags"""
        # Get all tags for this hotel
        tags = [tag.name for tag in obj.tags.all()]
        
        # If we have space-split tags (like the current issue), reconstruct them
        # This is a temporary fix for existing data
        if len(tags) > 1 and any(tag in ['،', 'به', 'حرم', 'مدرن', 'نزدیک'] for tag in tags):
            # This looks like space-split data, reconstruct the original comma-separated tags
            # Remove punctuation-only tags
            cleaned_tags = [tag for tag in tags if tag not in ['،', ''] and tag.strip()]
            
            if cleaned_tags:
                # Join meaningful parts and split by comma to get proper tags
                combined_text = ' '.join(cleaned_tags)
                # Split by comma to get individual tags
                proper_tags = [tag.strip() for tag in combined_text.split(',') if tag.strip()]
                return proper_tags
        
        # Check if we have a single tag that looks like it should be multiple tags
        if len(tags) == 1:
            tag_text = tags[0]
            # Check if this is the specific combined tag we're seeing
            if tag_text == "به حرم مدرن نزدیک":
                # Split this specific tag into meaningful parts
                return ["نزدیک به حرم", "مدرن"]
            
            # Check for other combined tags with similar patterns
            if any(word in tag_text for word in ['به', 'حرم', 'مدرن', 'نزدیک']):
                parts = tag_text.split()
                
                # Look for "نزدیک به حرم" pattern
                if 'نزدیک' in parts and 'به' in parts and 'حرم' in parts:
                    meaningful_tags = ["نزدیک به حرم"]
                    
                    # Add "مدرن" if it exists
                    if 'مدرن' in parts:
                        meaningful_tags.append("مدرن")
                    
                    return meaningful_tags
        
        # For properly stored tags, return them as-is
        return [tag for tag in tags if tag.strip()]
    
    def get_location(self, obj):
        """Get formatted location string"""
        return obj.location
    
    def get_seo(self, obj):
        """Get SEO data"""
        return obj.seo
    
    def get_sponsored(self, obj):
        """Get sponsored status from provider offerings"""
        # Check if any active provider offering is sponsored
        from .models import ProviderHotelOffering
        return ProviderHotelOffering.objects.filter(
            hotel=obj, 
            is_active=True, 
            sponsored=True
        ).exists()
    
    def get_refundable(self, obj):
        """Get refundable status from provider offerings"""
        # Check if any active provider offering is refundable
        return ProviderHotelOffering.objects.filter(
            hotel=obj, 
            is_active=True, 
            refundable=True
        ).exists()
    
    def get_currency(self, obj):
        """Get currency from provider offerings"""
        # Get the first active provider offering's currency, or default to hotel's currency
        offering = ProviderHotelOffering.objects.filter(
            hotel=obj, 
            is_active=True
        ).first()
        return offering.currency if offering else obj.currency
    
    def get_price_per_night(self, obj):
        """Get the minimum price per night from provider offerings"""
        check_in = self.context.get('check_in')
        check_out = self.context.get('check_out')
        
        if not check_in or not check_out:
            # If no dates provided, get the minimum price from all offerings
            offering = ProviderHotelOffering.objects.filter(
                hotel=obj,
                is_active=True,
                available_rooms__gt=0
            ).order_by('price_per_night').first()
        else:
            # Get price for specific dates
            offering = ProviderHotelOffering.objects.filter(
                hotel=obj,
                start_date__lte=check_out,
                end_date__gte=check_in,
                available_rooms__gt=0,
                is_active=True
            ).order_by('price_per_night').first()
        
        return float(offering.price_per_night) if offering else None
    
    def get_total_price(self, obj):
        """Calculate total price based on rooms, nights, adults, and children"""
        check_in = self.context.get('check_in')
        check_out = self.context.get('check_out')
        rooms_count = self.context.get('rooms_count', 1)
        adult_guests = self.context.get('adult_guests', 1)
        children_guests = self.context.get('children_guests', 0)
        
        if not check_in or not check_out:
            return None
        
        # Calculate number of nights
        nights = (check_out - check_in).days
        if nights <= 0:
            return None
        
        # Get the best offering for this hotel
        offering = ProviderHotelOffering.objects.filter(
            hotel=obj,
            start_date__lte=check_out,
            end_date__gte=check_in,
            available_rooms__gte=rooms_count,
            is_active=True
        ).order_by('price_per_night').first()
        
        if not offering:
            return None
        
        # Base price calculation: price_per_night * rooms * nights
        base_price = float(offering.price_per_night) * rooms_count * nights
        
        # Optional: Add surcharge for extra guests (if needed)
        # For now, we'll just return base price
        # You can add guest-based pricing logic here if needed
        
        return {
            'base_price': base_price,
            'price_per_night': float(offering.price_per_night),
            'nights': nights,
            'rooms': rooms_count,
            'adults': adult_guests,
            'children': children_guests,
            'currency': offering.currency
        }

class HotelSearchSerializer(serializers.Serializer):
    destination = serializers.CharField(required=True)
    departure_date = serializers.CharField(required=False, allow_blank=True)
    exit_date = serializers.CharField(required=False, allow_blank=True)
    rooms = serializers.IntegerField(required=True, min_value=1)
    adult_guests = serializers.IntegerField(required=True, min_value=1)
    children_guests = serializers.IntegerField(default=0, min_value=0)
    amenities = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    min_rating = serializers.FloatField(default=0, min_value=0)
    neighborhoods = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    sort_by = serializers.ChoiceField(choices=['price_asc', 'price_desc'], default='price_asc', required=False, allow_null=True)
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
            
            # Store both original Jalali dates and converted Gregorian dates
            data['departure_date'] = departure_date_obj
            data['exit_date'] = exit_date_obj
            data['original_departure_date'] = departure_date  # Keep original Jalali
            data['original_exit_date'] = exit_date  # Keep original Jalali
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


class HotelRoomTypeV2RequestSerializer(serializers.Serializer):
    month = serializers.CharField(required=True)
    start_date = serializers.CharField(required=True)
    end_date = serializers.CharField(required=True)

    @staticmethod
    def _parse_jalali_date(value, field_name):
        try:
            parts = value.strip().split('-')
            if len(parts) != 3:
                raise ValueError
            year, month, day = map(int, parts)
            return jdatetime.date(year, month, day)
        except ValueError:
            raise serializers.ValidationError(
                {field_name: "Invalid date format. Use YYYY-MM-DD (Jalali calendar)."}
            )

    def validate(self, data):
        month_raw = data.get('month', '').strip()
        if not month_raw:
            raise serializers.ValidationError({'month': "Month is required."})

        try:
            month_parts = month_raw.split('-')
            if len(month_parts) != 2:
                raise ValueError
            month_year, month_number = month_parts
            month_jalali = jdatetime.date(int(month_year), int(month_number), 1)
        except ValueError:
            raise serializers.ValidationError(
                {'month': "Invalid month format. Use YYYY-MM (Jalali calendar)."}
            )

        start_jalali = self._parse_jalali_date(data.get('start_date', ''), 'start_date')
        end_jalali = self._parse_jalali_date(data.get('end_date', ''), 'end_date')

        if start_jalali > end_jalali:
            raise serializers.ValidationError(
                "Start date must be before end date."
            )

        month_token = month_jalali.strftime('%Y-%m')
        if start_jalali.strftime('%Y-%m') != month_token or end_jalali.strftime('%Y-%m') != month_token:
            raise serializers.ValidationError(
                "Start and end dates must belong to the provided month."
            )

        data['month'] = month_token
        data['start_date_jalali'] = start_jalali
        data['end_date_jalali'] = end_jalali
        data['start_date_gregorian'] = start_jalali.togregorian()
        data['end_date_gregorian'] = end_jalali.togregorian()
        return data


class HotelSearchV2Serializer(serializers.Serializer):
    destination = serializers.CharField(required=True)
    month = serializers.CharField(required=True)
    start_date = serializers.CharField(required=True)
    end_date = serializers.CharField(required=True)
    rooms = serializers.IntegerField(required=True, min_value=1)
    adult_guests = serializers.IntegerField(required=True, min_value=1)
    children_guests = serializers.IntegerField(default=0, min_value=0)
    amenities = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    min_rating = serializers.FloatField(default=0, min_value=0)
    neighborhoods = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    sort_by = serializers.ChoiceField(
        choices=['price_asc', 'price_desc'],
        required=False,
        allow_null=True
    )
    page = serializers.IntegerField(default=1, min_value=1)

    @staticmethod
    def _parse_jalali_date(value, field_name):
        try:
            parts = value.strip().split('-')
            if len(parts) != 3:
                raise ValueError
            year, month, day = map(int, parts)
            return jdatetime.date(year, month, day)
        except ValueError:
            raise serializers.ValidationError(
                {field_name: "Invalid date format. Use YYYY-MM-DD (Jalali calendar)."}
            )

    def validate(self, data):
        month_raw = data.get('month', '').strip()
        if not month_raw:
            raise serializers.ValidationError({'month': "Month is required."})

        try:
            month_parts = month_raw.split('-')
            if len(month_parts) != 2:
                raise ValueError
            month_year, month_number = month_parts
            month_jalali = jdatetime.date(int(month_year), int(month_number), 1)
        except ValueError:
            raise serializers.ValidationError(
                {'month': "Invalid month format. Use YYYY-MM (Jalali calendar)."}
            )

        start_jalali = self._parse_jalali_date(data.get('start_date', ''), 'start_date')
        end_jalali = self._parse_jalali_date(data.get('end_date', ''), 'end_date')

        if start_jalali > end_jalali:
            raise serializers.ValidationError(
                "Start date must be before end date."
            )

        month_token = month_jalali.strftime('%Y-%m')
        if start_jalali.strftime('%Y-%m') != month_token or end_jalali.strftime('%Y-%m') != month_token:
            raise serializers.ValidationError(
                "Start and end dates must belong to the provided month."
            )

        data['month'] = month_token
        data['start_date_jalali'] = start_jalali
        data['end_date_jalali'] = end_jalali
        data['start_date_gregorian'] = start_jalali.togregorian()
        data['end_date_gregorian'] = end_jalali.togregorian()
        data['amenities'] = data.get('amenities') or ''
        data['neighborhoods'] = data.get('neighborhoods') or ''
        if data.get('sort_by') == '':
            data['sort_by'] = None
        return data
