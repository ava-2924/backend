from django.contrib import admin
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.contrib import messages
from django.utils.html import format_html
from django import forms
from django.db import models
import logging
import json
from datetime import timedelta
from .models import HotelChain, Hotel, HotelImage, RoomType, HotelRoomType, RoomAvailability, Amenity, HotelReview

# Set up logging
logger = logging.getLogger(__name__)

# =============================================================================
# AMENITY ADMIN
# =============================================================================

@admin.register(Amenity)
class AmenityAdmin(admin.ModelAdmin):
    list_display = ['name', 'english_name', 'category', 'is_filterable', 'display_order', 'icon', 'created_at']
    list_filter = ['category', 'is_filterable', 'created_at']
    search_fields = ['name', 'english_name', 'description', 'category']
    ordering = ['display_order', 'category', 'name']
    fields = ['name', 'english_name', 'description', 'icon', 'category', 'is_filterable', 'display_order']
    list_editable = ['is_filterable', 'display_order']


# =============================================================================
# HOTEL IMAGE ADMIN
# =============================================================================

class HotelImageInline(admin.TabularInline):
    """Inline for hotel images"""
    model = HotelImage
    extra = 0
    fields = ['image', 'optimized_image', 'caption', 'alt_text', 'is_primary', 'display_order', 'blurhash']
    readonly_fields = ['optimized_image', 'blurhash']
    ordering = ['display_order']
    
    def get_queryset(self, request):
        """Order images by display order"""
        return super().get_queryset(request).order_by('display_order')
    
    def get_formset(self, request, obj=None, **kwargs):
        """Customize the formset to handle unsaved instances"""
        formset = super().get_formset(request, obj, **kwargs)
        return formset


@admin.register(HotelImage)
class HotelImageAdmin(admin.ModelAdmin):
    list_display = ['hotel', 'image_preview', 'optimization_info', 'caption', 'is_primary', 'display_order', 'created_at']
    list_filter = ['hotel__city', 'is_primary', 'created_at']
    search_fields = ['hotel__name', 'caption', 'alt_text']
    ordering = ['hotel__name', 'display_order']
    readonly_fields = ['blurhash', 'image_size', 'optimized_size', 'compression_info']
    fields = [
        'hotel', 'image', 'optimized_image', 'caption', 'alt_text', 
        'is_primary', 'display_order', 'blurhash', 'image_size', 
        'optimized_size', 'compression_info'
    ]
    actions = ['regenerate_optimized_images', 'regenerate_blurhash']
    
    def image_preview(self, obj):
        """Display image thumbnail in admin"""
        if obj.image:
            return format_html(
                '<img src="{}" style="max-height: 50px; max-width: 50px; object-fit: cover;" />',
                obj.image.url
            )
        return "No image"
    image_preview.short_description = "Preview"
    
    def optimization_info(self, obj):
        """Display optimization information"""
        if obj.optimized_image and obj.compression_ratio:
            color = "green" if obj.compression_ratio > 20 else "orange" if obj.compression_ratio > 10 else "red"
            return format_html(
                '<span style="color: {};">{}% smaller</span><br/>'
                '<small>WebP optimized</small>',
                color, obj.compression_ratio
            )
        elif obj.image:
            return format_html('<span style="color: gray;">Not optimized</span>')
        return "-"
    optimization_info.short_description = "Optimization"
    
    def compression_info(self, obj):
        """Display detailed compression information"""
        if obj.image_size and obj.optimized_size:
            saved = obj.size_saved_bytes
            return format_html(
                '<strong>Original:</strong> {} KB<br/>'
                '<strong>Optimized:</strong> {} KB<br/>'
                '<strong>Saved:</strong> {} KB ({}%)',
                round(obj.image_size / 1024, 1),
                round(obj.optimized_size / 1024, 1),
                round(saved / 1024, 1) if saved else 0,
                obj.compression_ratio or 0
            )
        return "No optimization data available"
    compression_info.short_description = "Compression Details"
    
    def regenerate_optimized_images(self, request, queryset):
        """Regenerate optimized images for selected items"""
        count = 0
        for image_obj in queryset:
            if image_obj.image:
                image_obj.optimize_image()
                image_obj.save(update_fields=['optimized_image', 'blurhash', 'image_size', 'optimized_size'])
                count += 1
        
        self.message_user(
            request, 
            f"Successfully regenerated optimized images for {count} items."
        )
    regenerate_optimized_images.short_description = "Regenerate optimized images"
    
    def regenerate_blurhash(self, request, queryset):
        """Regenerate blurhash for selected items"""
        count = 0
        for image_obj in queryset:
            if image_obj.image and hasattr(image_obj.image, 'path'):
                try:
                    from core.utils import generate_blurhash
                    image_obj.blurhash = generate_blurhash(image_obj.image.path)
                    image_obj.save(update_fields=['blurhash'])
                    count += 1
                except Exception as e:
                    self.message_user(
                        request, 
                        f"Warning: Failed to generate blurhash for {image_obj.id}: {str(e)}",
                        level=messages.WARNING
                    )
        
        self.message_user(
            request, 
            f"Successfully regenerated blurhash for {count} items."
        )
    regenerate_blurhash.short_description = "Regenerate blurhash"
    
    def get_queryset(self, request):
        """Order by hotel name and display order"""
        return super().get_queryset(request).select_related('hotel')


# =============================================================================
# ROOM TYPE ADMIN (Independent - like HotelChain and City)
# =============================================================================

@admin.register(RoomType)
class RoomTypeAdmin(admin.ModelAdmin):
    list_display = ['name', 'capacity', 'max_adults', 'max_children_with_bed', 'max_children_without_bed', 'max_infants', 'bed_configuration', 'created_at']
    list_filter = ['capacity', 'max_adults', 'extra_bed_possible']
    search_fields = ['name', 'description']
    
    def get_fields(self, request, obj=None):
        """Return different fields for popup vs normal view"""
        if request.GET.get('_popup'):
            # Minimal required fields for popup (must include all required fields)
            return ['name', 'capacity', 'max_adults', 'max_children_with_bed', 'max_children_without_bed', 'max_infants', 'bed_configuration']
        # Full fields for normal view
        return [
            'name', 
            'description', 
            'capacity', 
            'max_adults',
            'max_children_with_bed',
            'max_children_without_bed',
            'max_children',  # Keep for backward compatibility during migration
            'max_infants',
            'extra_bed_possible',
            'bed_configuration', 
            'room_amenities'
        ]
    
    def response_add(self, request, obj, post_url_continue=None):
        """Override to properly handle popup responses"""
        if request.POST.get('_popup'):
            from django.http import HttpResponse
            return HttpResponse(
                f'<!DOCTYPE html><html><head><title></title></head><body>'
                f'<script type="text/javascript">'
                f'opener.dismissAddRelatedObjectPopup(window, "{obj.pk}", "{obj}");'
                f'</script></body></html>'
            )
        return super().response_add(request, obj, post_url_continue)
    
    def response_change(self, request, obj):
        """Override to properly handle popup responses when editing"""
        if request.POST.get('_popup'):
            from django.http import HttpResponse
            return HttpResponse(
                f'<!DOCTYPE html><html><head><title></title></head><body>'
                f'<script type="text/javascript">'
                f'opener.dismissAddRelatedObjectPopup(window, "{obj.pk}", "{obj}");'
                f'</script></body></html>'
            )
        return super().response_change(request, obj)

# =============================================================================
# HOTEL CHAIN ADMIN
# =============================================================================

@admin.register(HotelChain)
class HotelChainAdmin(admin.ModelAdmin):
    list_display = ['name', 'created_at', 'updated_at']
    search_fields = ['name']
    fields = ['name']
    
    def response_add(self, request, obj, post_url_continue=None):
        """Override to properly handle popup responses"""
        if request.POST.get('_popup'):
            from django.http import HttpResponse
            return HttpResponse(
                f'<!DOCTYPE html><html><head><title></title></head><body>'
                f'<script type="text/javascript">'
                f'opener.dismissAddRelatedObjectPopup(window, "{obj.pk}", "{obj}");'
                f'</script></body></html>'
            )
        return super().response_add(request, obj, post_url_continue)
    
    def response_change(self, request, obj):
        """Override to properly handle popup responses when editing"""
        if request.POST.get('_popup'):
            from django.http import HttpResponse
            return HttpResponse(
                f'<!DOCTYPE html><html><head><title></title></head><body>'
                f'<script type="text/javascript">'
                f'opener.dismissAddRelatedObjectPopup(window, "{obj.pk}", "{obj}");'
                f'</script></body></html>'
            )
        return super().response_change(request, obj)

# =============================================================================
# HOTEL ADMIN
# =============================================================================

class HotelAdminForm(forms.ModelForm):
    """Custom form for Hotel with enhanced validation"""
    
    # Custom text field for SEO keywords (easier for Persian input)
    seo_keywords_text = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'rows': 3, 
            'cols': 50,
            'placeholder': 'هتل مشهد, نزدیک به حرم, هتل لوکس (separate keywords with commas)'
        }),
        label='SEO Keywords (Persian-friendly)',
        help_text='Enter keywords separated by commas. Persian text is fully supported.'
    )
    
    class Meta:
        model = Hotel
        fields = '__all__'
        widgets = {
            'custom_amenities': forms.Textarea(attrs={'rows': 3, 'cols': 50}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Ensure tags field is properly handled for unsaved instances
        if 'tags' in self.fields:
            self.fields['tags'].required = False
        
        # Hide the raw JSON field
        if 'seo_keywords' in self.fields:
            self.fields['seo_keywords'].widget = forms.HiddenInput()
        
        # Populate the text field from existing keywords
        if self.instance and self.instance.pk and self.instance.seo_keywords:
            if isinstance(self.instance.seo_keywords, list):
                self.initial['seo_keywords_text'] = ', '.join(self.instance.seo_keywords)
    
    def clean_custom_amenities(self):
        """Validate custom amenities JSON field"""
        amenities = self.cleaned_data.get('custom_amenities')
        # noisy debug removed
        
        if amenities:
            if isinstance(amenities, str):
                try:
                    amenities = json.loads(amenities)
                    # noisy debug removed
                except json.JSONDecodeError as e:
                    logger.error(f"Invalid JSON in custom amenities: {e}")
                    raise forms.ValidationError(f"Invalid JSON format in custom amenities: {e}")
            
            if not isinstance(amenities, dict):
                logger.error(f"Custom amenities must be a dictionary, got: {type(amenities)}")
                raise forms.ValidationError("Custom amenities must be a valid JSON object (dictionary)")
        
        return amenities or {}
    
    def clean_stars(self):
        """Validate star rating field"""
        stars = self.cleaned_data.get('stars')
        # noisy debug removed
        
        if stars is not None and (stars < 0 or stars > 5):
            logger.error(f"Invalid star rating: {stars}")
            raise forms.ValidationError("Star rating must be between 0 and 5")
        
        return stars
    
    def clean(self):
        """Process SEO keywords from text field"""
        cleaned_data = super().clean()
        
        # Convert comma-separated keywords to list
        seo_keywords_text = cleaned_data.get('seo_keywords_text', '').strip()
        
        if seo_keywords_text:
            # Split by comma and clean up each keyword
            keywords = [k.strip() for k in seo_keywords_text.split(',') if k.strip()]
            cleaned_data['seo_keywords'] = keywords
        else:
            # Always provide an empty list, never null
            cleaned_data['seo_keywords'] = []
        
        return cleaned_data
    

# Inline for HotelRoomType under Hotel
class HotelRoomTypeInline(admin.TabularInline):
    model = HotelRoomType
    extra = 1
    fields = ['room_type', 'total_rooms']
    
    def get_formset(self, request, obj=None, **kwargs):
        """Customize the formset"""
        formset = super().get_formset(request, obj, **kwargs)
        # Ensure the formset handles unsaved instances properly
        return formset

# Inline for HotelReview under Hotel
class HotelReviewInline(admin.TabularInline):
    """Inline for hotel external reviews"""
    model = HotelReview
    extra = 0
    fields = ['site_name', 'rating', 'review_count', 'review_url', 'is_active']
    ordering = ['-rating', 'site_name']
    
    def get_queryset(self, request):
        """Order reviews by rating"""
        return super().get_queryset(request).order_by('-rating', 'site_name')

@admin.register(Hotel)
class HotelAdmin(admin.ModelAdmin):
    form = HotelAdminForm
    list_display = ['name', 'city', 'chain', 'stars_display', 'seo_status', 'amenities_count', 'images_count', 'tags_count', 'created_at']
    list_filter = ['city__name', 'chain', 'stars']
    search_fields = ['name', 'city__name', 'chain__name']
    inlines = [HotelImageInline, HotelRoomTypeInline, HotelReviewInline]
    filter_horizontal = ['amenities', 'tags']  # Better UX for many-to-many selection
    fieldsets = (
        ('Basic Information', {
            'fields': ('chain', 'city', 'neighborhood', 'name', 'address', 'stars')
        }),
        ('Amenities', {
            'fields': ('amenities', 'custom_amenities'),
            'description': 'Select structured amenities and add custom ones as JSON'
        }),
        ('Tags', {
            'fields': ('tags',),
            'description': 'Add flexible tags for filtering and categorization'
        }),
        ('SEO Fields', {
            'fields': ('seo_title', 'seo_description', 'seo_keywords_text', 'seo_keywords'),
            'description': 'SEO fields for search engine optimization. Use the text field for easy keyword entry (comma-separated).'
        }),
        ('Location', {
            'fields': ('latitude', 'longitude', 'currency'),
            'classes': ('collapse',),
            'description': 'Location and currency settings'
        }),
    )
    
    def get_queryset(self, request):
        """Optimize queries and handle unsaved instances"""
        return super().get_queryset(request).select_related('city', 'chain', 'neighborhood')
    
    
    def stars_display(self, obj):
        """Display star rating with visual stars"""
        if obj.stars == 0:
            return "No rating"
        stars_html = "★" * obj.stars + "☆" * (5 - obj.stars)
        return format_html('<span style="color: gold;">{}</span>', stars_html)
    stars_display.short_description = 'Stars'
    stars_display.admin_order_field = 'stars'
    
    def images_count(self, obj):
        """Display count of images"""
        if not obj or not obj.pk:
            return format_html('<span style="color: gray;">-</span>')
        
        try:
            count = obj.images.count()
            if count > 0:
                primary = obj.primary_image
                if primary:
                    return format_html(
                        '<span style="color: green;">{} images</span> <br/>'
                        '<img src="{}" style="max-height: 30px; max-width: 30px; object-fit: cover;" />',
                        count, primary.image.url
                    )
                return format_html('<span style="color: green;">{} images</span>', count)
        except Exception:
            pass
        return format_html('<span style="color: gray;">No images</span>')
    images_count.short_description = 'Images'
    
    def amenities_count(self, obj):
        """Display count of amenities"""
        if not obj or not obj.pk:
            return format_html('<span style="color: gray;">-</span>')
        
        try:
            return obj.amenities.count()
        except Exception:
            return 0
    amenities_count.short_description = 'Amenities'
    amenities_count.admin_order_field = 'amenities__count'
    
    def tags_count(self, obj):
        """Display count of tags"""
        if not obj or not obj.pk:
            return format_html('<span style="color: gray;">-</span>')
        
        try:
            return obj.tags.count()
        except Exception:
            return 0
    tags_count.short_description = 'Tags'
    tags_count.admin_order_field = 'tags__count'
    
    def seo_status(self, obj):
        """Display SEO completion status"""
        if not obj or not obj.pk:
            return format_html('<span style="color: gray;">-</span>')
        
        try:
            has_title = bool(obj.seo_title)
            has_description = bool(obj.seo_description)
            has_keywords = bool(obj.seo_keywords and len(obj.seo_keywords) > 0)
            
            completed_fields = sum([has_title, has_description, has_keywords])
            total_fields = 3
            
            if completed_fields == total_fields:
                return format_html('<span style="color: green;">✓ Complete ({}/{})</span>', completed_fields, total_fields)
            elif completed_fields > 0:
                return format_html('<span style="color: orange;">⚠ Partial ({}/{})</span>', completed_fields, total_fields)
            else:
                return format_html('<span style="color: red;">✗ Empty ({}/{})</span>', completed_fields, total_fields)
        except Exception:
            return format_html('<span style="color: gray;">-</span>')
    seo_status.short_description = 'SEO Status'
    
    def external_rating_display(self, obj):
        """Display external rating summary"""
        # Safety check for unsaved instances
        if not obj or not obj.pk:
            return format_html('<span style="color: gray;">-</span>')
        
        try:
            rating_summary = obj.external_rating_summary
            if rating_summary and rating_summary.get('average_rating'):
                stars_html = "★" * int(rating_summary['average_rating']) + "☆" * (5 - int(rating_summary['average_rating']))
                return format_html(
                    '<span style="color: gold;">{} ({})</span><br/>'
                    '<small>{} sites • {} reviews</small>',
                    stars_html, rating_summary['average_rating'], rating_summary['total_sites'], rating_summary['total_review_count']
                )
        except Exception:
            pass
        return format_html('<span style="color: gray;">No external ratings</span>')
    external_rating_display.short_description = 'External Rating'

# =============================================================================
# HOTEL ROOM TYPE ADMIN
# =============================================================================

class HotelRoomTypeAdminForm(forms.ModelForm):
    """Custom form for HotelRoomType"""
    
    class Meta:
        model = HotelRoomType
        fields = '__all__'
    
    def clean_total_rooms(self):
        """Validate total_rooms field"""
        total_rooms = self.cleaned_data.get('total_rooms')
        # noisy debug removed
        
        if total_rooms is not None and total_rooms <= 0:
            logger.error(f"Invalid total_rooms: {total_rooms}")
            raise forms.ValidationError("Total rooms must be greater than 0")
        
        return total_rooms
    
    # def clean_price_per_night(self):
    #     """Validate price_per_night field"""
    #     price = self.cleaned_data.get('price_per_night')
    #     logger.info(f"Validating price_per_night: {price}")
        
    #     if price is not None and price <= 0:
    #         logger.error(f"Invalid price: {price}")
    #         raise forms.ValidationError("Price must be greater than 0")
        
    #     return price

@admin.register(HotelRoomType)
class HotelRoomTypeAdmin(admin.ModelAdmin):
    form = HotelRoomTypeAdminForm
    list_display = ['hotel', 'room_type', 'total_rooms', 'created_at']
    list_filter = ['hotel__city', 'hotel', 'room_type']
    search_fields = ['hotel__name', 'room_type__name']

# =============================================================================
# ROOM AVAILABILITY ADMIN
# =============================================================================

# Inline for RoomAvailability under HotelRoomType
class RoomAvailabilityInline(admin.TabularInline):
    model = RoomAvailability
    extra = 1
    fields = ['start_date', 'end_date', 'available_rooms']
    ordering = ['start_date']

class RoomAvailabilityAdminForm(forms.ModelForm):
    """Custom form for RoomAvailability with Gregorian date pickers"""
    
    class Meta:
        model = RoomAvailability
        fields = '__all__'
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
        }
    
    def clean_available_rooms(self):
        """Validate available_rooms field"""
        available_rooms = self.cleaned_data.get('available_rooms')
        # noisy debug removed
        
        if available_rooms is not None and available_rooms < 0:
            logger.error(f"Invalid available_rooms: {available_rooms}")
            raise forms.ValidationError("Available rooms cannot be negative")
        
        return available_rooms
    
    def clean(self):
        """Validate date range"""
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')
        
        if start_date and end_date and start_date > end_date:
            raise forms.ValidationError("Start date cannot be after end date.")
        
        return cleaned_data

@admin.register(RoomAvailability)
class RoomAvailabilityAdmin(admin.ModelAdmin):
    form = RoomAvailabilityAdminForm
    list_display = ['hotel_room_type', 'date_range_display', 'available_rooms', 'total_rooms', 'occupancy_rate', 'duration_days', 'created_at']
    list_filter = ['hotel_room_type__hotel__city', 'hotel_room_type__hotel', 'hotel_room_type__room_type', 'start_date']
    search_fields = ['hotel_room_type__hotel__name', 'hotel_room_type__room_type__name']
    actions = ['set_zero_availability', 'reset_to_total_rooms', 'initialize_availability', 'initialize_hotel_availability']
    date_hierarchy = 'start_date'
    ordering = ['start_date', 'hotel_room_type__hotel__name']
    
    def date_range_display(self, obj):
        """Display date range in a readable format"""
        return f"{obj.start_date} to {obj.end_date}"
    date_range_display.short_description = 'Date Range'

    def total_rooms(self, obj):
        return obj.hotel_room_type.total_rooms
    total_rooms.short_description = 'Total Rooms'
    total_rooms.admin_order_field = 'hotel_room_type__total_rooms'

    def occupancy_rate(self, obj):
        if obj.hotel_room_type.total_rooms > 0:
            rate = ((obj.hotel_room_type.total_rooms - obj.available_rooms) / obj.hotel_room_type.total_rooms) * 100
            return f"{rate:.1f}%"
        return "0%"
    occupancy_rate.short_description = 'Occupancy Rate'

    def set_zero_availability(self, request, queryset):
        queryset.update(available_rooms=0)
        self.message_user(request, "Selected availabilities set to zero.")
    set_zero_availability.short_description = "Mark as fully booked"

    def reset_to_total_rooms(self, request, queryset):
        for availability in queryset:
            availability.available_rooms = availability.hotel_room_type.total_rooms
            availability.save()
        self.message_user(request, "Selected availabilities reset to total rooms.")
    reset_to_total_rooms.short_description = "Reset to total rooms"

    def initialize_availability(self, request, queryset):
        days = 365  # Default to 1 year
        start_date = timezone.now().date()
        end_date = start_date + timedelta(days=days)
        for hotel_room_type in HotelRoomType.objects.all():
            RoomAvailability.objects.get_or_create(
                hotel_room_type=hotel_room_type,
                start_date=start_date,
                end_date=end_date,
                defaults={'available_rooms': hotel_room_type.total_rooms}
            )
        self.message_user(request, f"Initialized availability for all hotel room types until {end_date}.")
    initialize_availability.short_description = "Initialize availability for 1 year"

    def initialize_hotel_availability(self, request, queryset):
        """Initialize availability for a specific hotel's room types"""
        days = 365
        start_date = timezone.now().date()
        end_date = start_date + timedelta(days=days)
        
        # Get unique hotels from selected availabilities
        hotels = set()
        for availability in queryset:
            hotels.add(availability.hotel_room_type.hotel)
        
        for hotel in hotels:
            for hotel_room_type in hotel.hotel_room_types.all():
                RoomAvailability.objects.get_or_create(
                    hotel_room_type=hotel_room_type,
                    start_date=start_date,
                    end_date=end_date,
                    defaults={'available_rooms': hotel_room_type.total_rooms}
                )
        self.message_user(request, f"Initialized availability for selected hotels until {end_date}.")
    initialize_hotel_availability.short_description = "Initialize availability for selected hotels"


# =============================================================================
# HOTEL REVIEW ADMIN
# =============================================================================

@admin.register(HotelReview)
class HotelReviewAdmin(admin.ModelAdmin):
    list_display = ['hotel', 'site_name', 'rating_display', 'review_count', 'is_active', 'created_at']
    list_filter = ['hotel__city', 'site_name', 'is_active', 'created_at']
    search_fields = ['hotel__name', 'site_name']
    ordering = ['hotel__name', '-rating']
    fields = ['hotel', 'site_name', 'rating', 'review_count', 'review_url', 'is_active']
    
    def rating_display(self, obj):
        """Display rating with visual stars"""
        stars_html = "★" * int(obj.rating) + "☆" * (5 - int(obj.rating))
        return format_html(
            '<span style="color: gold;">{} ({})</span>',
            stars_html, obj.rating
        )
    rating_display.short_description = 'Rating'
    rating_display.admin_order_field = 'rating'
    
    def get_queryset(self, request):
        """Optimize queries"""
        return super().get_queryset(request).select_related('hotel', 'hotel__city')