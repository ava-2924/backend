from django.db import models
from django.utils.translation import gettext_lazy as _
from django.core.exceptions import ValidationError
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.core.files.storage import default_storage
from locations.models import City, Neighborhood
from core.models import TimeStampedModel, Tag
from core.utils import rename_image, generate_blurhash
import os
from PIL import Image
from io import BytesIO


def hotel_optimized_image_path(instance, filename):
    """Generate upload path for optimized hotel images"""
    # Extract the base filename without extension
    base_name = filename.split('.')[0]
    ext = filename.split('.')[-1] if '.' in filename else 'webp'
    return f'hotelimages/optimized/{base_name}_opt.{ext}'

class HotelChain(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

class Amenity(TimeStampedModel):
    """Structured amenities for hotels (e.g., WiFi, Pool, Spa)"""
    name = models.CharField(max_length=100, unique=True, verbose_name=_('Name'))
    english_name = models.CharField(
        max_length=100, 
        unique=True, 
        verbose_name=_('English Name'),
        help_text=_('English identifier for filtering (e.g., "free-wifi", "pet-friendly")')
    )
    description = models.TextField(blank=True, verbose_name=_('Description'))
    icon = models.CharField(max_length=50, blank=True, verbose_name=_('Icon Class'), 
                           help_text=_('CSS class for icon (e.g., "fas fa-wifi")'))
    category = models.CharField(max_length=50, blank=True, verbose_name=_('Category'),
                               help_text=_('Category like "technology", "recreation", "dining"'))
    is_filterable = models.BooleanField(
        default=False,
        verbose_name=_('Show in Filters'),
        help_text=_('If checked, this amenity will appear in search filters')
    )
    display_order = models.PositiveIntegerField(
        default=0,
        verbose_name=_('Display Order'),
        help_text=_('Order in which amenities appear in filters (lower numbers first)')
    )
    
    class Meta:
        verbose_name = _('Amenity')
        verbose_name_plural = _('Amenities')
        ordering = ['display_order', 'category', 'name']

    def __str__(self):
        return f"{self.name} ({self.category})" if self.category else self.name


class HotelImage(TimeStampedModel):
    """Model for hotel images - up to 5 images per hotel"""
    hotel = models.ForeignKey(
        'Hotel',
        on_delete=models.CASCADE,
        related_name='images',
        verbose_name=_('Hotel')
    )
    image = models.ImageField(
        upload_to=rename_image,
        verbose_name=_('Original Image'),
        help_text=_('Original hotel image (JPG, PNG, WebP recommended)')
    )
    optimized_image = models.ImageField(
        upload_to=hotel_optimized_image_path,
        blank=True,
        null=True,
        verbose_name=_('Optimized Image'),
        help_text=_('WebP optimized version (auto-generated)')
    )
    blurhash = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        verbose_name=_('Blurhash'),
        help_text=_('Compact placeholder hash for fast loading')
    )
    image_size = models.PositiveIntegerField(
        blank=True,
        null=True,
        verbose_name=_('Image Size (bytes)'),
        help_text=_('Size of the original image file')
    )
    optimized_size = models.PositiveIntegerField(
        blank=True,
        null=True,
        verbose_name=_('Optimized Size (bytes)'),
        help_text=_('Size of the optimized image file')
    )
    caption = models.CharField(
        max_length=200,
        blank=True,
        verbose_name=_('Caption'),
        help_text=_('Optional caption for the image')
    )
    alt_text = models.CharField(
        max_length=200,
        blank=True,
        verbose_name=_('Alt Text'),
        help_text=_('Alternative text for accessibility')
    )
    is_primary = models.BooleanField(
        default=False,
        verbose_name=_('Primary Image'),
        help_text=_('Set as the main image for the hotel')
    )
    display_order = models.PositiveIntegerField(
        default=0,
        verbose_name=_('Display Order'),
        help_text=_('Order in which images are displayed (0 = first)')
    )

    class Meta:
        verbose_name = _('Hotel Image')
        verbose_name_plural = _('Hotel Images')
        ordering = ['display_order', 'created_at']
        # Ensure only one primary image per hotel
        constraints = [
            models.UniqueConstraint(
                fields=['hotel', 'is_primary'],
                condition=models.Q(is_primary=True),
                name='unique_primary_image_per_hotel'
            )
        ]

    def __str__(self):
        return f"{self.hotel.name} - {self.caption or 'Image'}"

    def clean(self):
        """Validate hotel image constraints"""
        # Only perform validation if the hotel is saved
        if not self.hotel or not self.hotel.pk:
            return
            
        if self.is_primary:
            # Check if there's already a primary image for this hotel
            existing_primary = HotelImage.objects.filter(
                hotel=self.hotel,
                is_primary=True
            ).exclude(pk=self.pk)
            
            if existing_primary.exists():
                raise ValidationError(
                    "Only one image can be set as primary per hotel. "
                    "Please uncheck the primary flag on other images first."
                )
        
        # Ensure maximum 5 images per hotel
        if not self.pk:  # Only for new images
            current_count = HotelImage.objects.filter(hotel=self.hotel).count()
            if current_count >= 5:
                raise ValidationError(
                    "Maximum 5 images allowed per hotel. "
                    "Please delete an existing image before adding a new one."
                )

    def optimize_image(self):
        """Optimize the uploaded image to WebP format"""
        if not self.image:
            return
        
        try:
            # Open the original image
            with Image.open(self.image.path) as img:
                # Convert to RGB if necessary (for PNG with transparency)
                if img.mode in ('RGBA', 'LA', 'P'):
                    # Create a white background for transparent images
                    background = Image.new('RGB', img.size, (255, 255, 255))
                    if img.mode == 'P':
                        img = img.convert('RGBA')
                    background.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
                    img = background
                elif img.mode != 'RGB':
                    img = img.convert('RGB')
                
                # Resize if too large (max 1920px width)
                max_width = 1920
                if img.width > max_width:
                    ratio = max_width / img.width
                    new_height = int(img.height * ratio)
                    img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)
                
                # Save as WebP with high quality
                output_buffer = BytesIO()
                img.save(output_buffer, format='WebP', quality=85, optimize=True)
                output_buffer.seek(0)
                
                # Generate optimized filename
                original_name = os.path.basename(self.image.name)
                name, ext = os.path.splitext(original_name)
                optimized_filename = f"{name}_optimized.webp"
                
                # Save optimized image
                optimized_path = hotel_optimized_image_path(self, optimized_filename)
                optimized_file = default_storage.save(optimized_path, output_buffer)
                
                # Update model fields
                self.optimized_image = optimized_file
                self.optimized_size = len(output_buffer.getvalue())
                
                # Generate blurhash
                self.blurhash = generate_blurhash(self.image.path)
                
                # Store original image size
                self.image_size = self.image.size
                
        except Exception as e:
            # swallow optimization errors silently in production; use logging if needed
            pass
    
    def save(self, *args, **kwargs):
        """Override save to handle primary image logic and image optimization"""
        self.full_clean()
        
        # Check if image is new or changed
        if self.pk:
            try:
                old_instance = HotelImage.objects.get(pk=self.pk)
                image_changed = old_instance.image != self.image
            except HotelImage.DoesNotExist:
                image_changed = bool(self.image)
        else:
            image_changed = bool(self.image)
        
        # Save first to get the instance
        super().save(*args, **kwargs)
        
        # Optimize image if it's new or changed and has an image
        if image_changed and self.image and hasattr(self.image, 'path'):
            try:
                self.optimize_image()
                # Save again to store the optimized image and blurhash
                super().save(update_fields=['optimized_image', 'blurhash', 'image_size', 'optimized_size'])
            except Exception:
                # If optimization fails, continue without it
                pass
    
    @property
    def compression_ratio(self):
        """Calculate compression ratio"""
        if self.image_size and self.optimized_size:
            return round((1 - self.optimized_size / self.image_size) * 100, 1)
        return None
    
    @property
    def size_saved_bytes(self):
        """Calculate bytes saved through optimization"""
        if self.image_size and self.optimized_size:
            return self.image_size - self.optimized_size
        return None


class Hotel(TimeStampedModel):
    """Hotel model with both structured amenities and flexible tags"""
    chain = models.ForeignKey(HotelChain, on_delete=models.SET_NULL, null=True, related_name='hotels')
    city = models.ForeignKey(City, on_delete=models.CASCADE, related_name='hotels')
    neighborhood = models.ForeignKey(Neighborhood, on_delete=models.SET_NULL, null=True, blank=True, 
                                   related_name='hotels', verbose_name=_('Neighborhood'))
    name = models.CharField(max_length=200)
    address = models.TextField(blank=True, verbose_name=_('Address'), 
                             help_text=_('Full street address of the hotel'))
    stars = models.PositiveIntegerField(
        default=0,
        verbose_name=_('Star Rating'),
        help_text=_('Hotel star rating (0-5 stars)')
    )
    amenities = models.ManyToManyField(Amenity, blank=True, related_name='hotels', verbose_name=_('Amenities'))
    # Keep legacy JSON field for backward compatibility or custom amenities
    custom_amenities = models.JSONField(default=dict, blank=True, verbose_name=_('Custom Amenities'),
                                      help_text=_('Additional amenities as JSON (e.g., {"wifi": true, "pool": true})'))
    
    # Tags for flexible categorization
    tags = models.ManyToManyField(
        Tag, 
        blank=True, 
        related_name='hotels',
        verbose_name=_('Tags'),
        help_text=_('Select tags for this hotel (supports Persian text)')
    )
    
    # SEO fields
    seo_title = models.CharField(
        max_length=200, 
        blank=True, 
        verbose_name=_('SEO Title'),
        help_text=_('SEO title for search engines')
    )
    seo_description = models.TextField(
        blank=True, 
        verbose_name=_('SEO Description'),
        help_text=_('SEO description for search engines')
    )
    seo_keywords = models.JSONField(
        default=list, 
        blank=True,
        null=False,
        verbose_name=_('SEO Keywords'),
        help_text=_('SEO keywords as a list (e.g., ["hotel istanbul", "bosphorus view"])')
    )
    
    # Location fields
    latitude = models.DecimalField(
        max_digits=10, 
        decimal_places=7, 
        null=True, 
        blank=True,
        verbose_name=_('Latitude'),
        help_text=_('Hotel latitude coordinate')
    )
    longitude = models.DecimalField(
        max_digits=10, 
        decimal_places=7, 
        null=True, 
        blank=True,
        verbose_name=_('Longitude'),
        help_text=_('Hotel longitude coordinate')
    )
    
    # Currency
    currency = models.CharField(
        max_length=10, 
        default='تومان',
        verbose_name=_('Currency'),
        help_text=_('Default currency for this hotel')
    )

    class Meta:
        ordering = ['name']

    def __str__(self):
        location = f"{self.city.name}"
        if self.neighborhood:
            location = f"{self.neighborhood.name}, {location}"
        return f"{self.name} ({location})"
    
    def clean(self):
        """Validate hotel data"""
        if self.stars > 5:
            raise ValidationError("Star rating cannot exceed 5 stars.")
    
    @property
    def star_display(self):
        """Return star rating as a string with stars"""
        if self.stars == 0:
            return "No rating"
        return "★" * self.stars + "☆" * (5 - self.stars)
    
    @property
    def primary_image(self):
        """Get the primary image for this hotel"""
        return self.images.filter(is_primary=True).first()
    
    @property
    def all_amenities(self):
        """Get both structured amenities and custom amenities"""
        structured = list(self.amenities.values_list('name', flat=True))
        custom = list(self.custom_amenities.keys()) if self.custom_amenities else []
        return structured + custom
    
    @property
    def external_average_rating(self):
        """Get the average rating from external sites"""
        from .models import HotelReview
        return HotelReview.get_average_rating(self)
    
    @property
    def external_rating_summary(self):
        """Get detailed external rating summary"""
        from .models import HotelReview
        return HotelReview.get_rating_summary(self)
    
    @property
    def location(self):
        """Get formatted location string"""
        location_parts = []
        if self.neighborhood:
            location_parts.append(self.neighborhood.name)
        if self.city:
            location_parts.append(self.city.name)
        return "، ".join(location_parts) if location_parts else ""
    
    @property
    def seo(self):
        """Get SEO data as a dictionary"""
        return {
            'title': self.seo_title or f"{self.name} - رزرو هتل",
            'description': self.seo_description or f"رزرو هتل {self.name} در {self.location}",
            'keywords': self.seo_keywords or []
        }
    
    def get_amenities_by_category(self):
        """Group amenities by category for display"""
        from collections import defaultdict
        grouped = defaultdict(list)
        
        # Add structured amenities
        for amenity in self.amenities.all():
            category = amenity.category or 'other'
            grouped[category].append({
                'name': amenity.name,
                'description': amenity.description,
                'icon': amenity.icon,
                'type': 'structured'
            })
        
        # Add custom amenities
        if self.custom_amenities:
            grouped['custom'].append({
                'name': 'Custom',
                'items': self.custom_amenities,
                'type': 'custom'
            })
        
        return dict(grouped)
    
    # Custom save method removed to fix admin error
    # Tag processing is now handled in the serializer

class RoomType(TimeStampedModel):
    """Independent room type definitions (like HotelChain and City)"""
    name = models.CharField(max_length=100, unique=True)  # e.g., 'Deluxe Double', 'Standard Twin'
    description = models.TextField(blank=True)
    capacity = models.PositiveIntegerField()  # Max number of people per room
    bed_configuration = models.CharField(max_length=100)  # e.g., '1 double bed', '2 single beds'
    # base_price_per_night = models.DecimalField(max_digits=10, decimal_places=2)  # Base price, can be overridden per hotel
    room_amenities = models.JSONField(default=dict, blank=True)  # e.g., {'balcony': True}
    max_adults = models.PositiveIntegerField()
    max_children_with_bed = models.PositiveIntegerField(default=0, help_text="Maximum number of children (age >= 2) with bed")
    max_children_without_bed = models.PositiveIntegerField(default=0, help_text="Maximum number of children (age >= 2) without bed")
    max_children = models.PositiveIntegerField(null=True, blank=True, help_text="Deprecated: Use max_children_with_bed and max_children_without_bed instead")
    max_infants = models.PositiveIntegerField()
    extra_bed_possible = models.BooleanField(default=False)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.capacity} people)"

class HotelRoomType(TimeStampedModel):
    """Many-to-many relationship between Hotel and RoomType with hotel-specific data"""
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name='hotel_room_types')
    room_type = models.ForeignKey(RoomType, on_delete=models.CASCADE, related_name='hotel_room_types')
    total_rooms = models.PositiveIntegerField()  # How many rooms of this type in this hotel
    # price_per_night = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)  # Override base price if needed

    class Meta:
        ordering = ['hotel', 'room_type']
        unique_together = ['hotel', 'room_type']

    def __str__(self):
        return f"{self.hotel.name} - {self.room_type.name} ({self.total_rooms} rooms)"

class RoomAvailability(TimeStampedModel):
    """Tracks availability per hotel-roomtype-date range"""
    hotel_room_type = models.ForeignKey(HotelRoomType, on_delete=models.CASCADE, related_name='availabilities')
    start_date = models.DateField(help_text="Start date of availability period")
    end_date = models.DateField(help_text="End date of availability period")
    available_rooms = models.PositiveIntegerField()  # Available rooms during this period

    class Meta:
        ordering = ['start_date']
        unique_together = ['hotel_room_type', 'start_date', 'end_date']

    def __str__(self):
        return f"{self.available_rooms} available for {self.hotel_room_type} from {self.start_date} to {self.end_date}"
    
    def clean(self):
        from django.core.exceptions import ValidationError
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValidationError("Start date cannot be after end date.")
    
    @property
    def duration_days(self):
        """Calculate the number of days in this availability period"""
        if self.start_date and self.end_date:
            return (self.end_date - self.start_date).days + 1
        return 0


class HotelReview(TimeStampedModel):
    """External site reviews/ratings for hotels (e.g., TripAdvisor, Booking.com)"""
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name='external_reviews')
    site_name = models.CharField(max_length=100, help_text="Name of the external site (e.g., TripAdvisor, Booking.com)")
    rating = models.DecimalField(
        max_digits=3, 
        decimal_places=1, 
        help_text="Rating from the external site (0.0 to 5.0)"
    )
    review_count = models.PositiveIntegerField(
        default=0,
        help_text="Number of reviews this rating is based on"
    )
    review_url = models.URLField(
        blank=True, 
        null=True,
        help_text="URL to the external site's review page"
    )
    is_active = models.BooleanField(default=True, help_text="Whether this review is currently active")

    class Meta:
        ordering = ['-rating', 'site_name']
        unique_together = ['hotel', 'site_name']
        verbose_name = "Hotel External Review"
        verbose_name_plural = "Hotel External Reviews"

    def __str__(self):
        return f"{self.hotel.name} - {self.site_name}: {self.rating}/5.0"

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.rating < 0 or self.rating > 5:
            raise ValidationError("Rating must be between 0.0 and 5.0")
        
        # Check if hotel already has 5 reviews
        if not self.pk and self.hotel and self.hotel.pk:  # Only check for new instances with saved hotels
            existing_reviews = HotelReview.objects.filter(hotel=self.hotel, is_active=True).count()
            if existing_reviews >= 5:
                raise ValidationError("Each hotel can have a maximum of 5 external site reviews")

    @classmethod
    def get_average_rating(cls, hotel):
        """Calculate the average rating for a hotel from all active external reviews"""
        active_reviews = cls.objects.filter(hotel=hotel, is_active=True)
        if not active_reviews.exists():
            return None
        
        total_rating = sum(review.rating for review in active_reviews)
        return round(total_rating / active_reviews.count(), 1)

    @classmethod
    def get_rating_summary(cls, hotel):
        """Get detailed rating summary for a hotel"""
        active_reviews = cls.objects.filter(hotel=hotel, is_active=True)
        if not active_reviews.exists():
            return {
                'average_rating': None,
                'total_sites': 0,
                'total_review_count': 0,
                'reviews': []
            }
        
        reviews_data = []
        total_review_count = 0
        for review in active_reviews:
            reviews_data.append({
                'site_name': review.site_name,
                'rating': float(review.rating),
                'review_count': review.review_count,
                'review_url': review.review_url
            })
            total_review_count += review.review_count
        
        average_rating = cls.get_average_rating(hotel)
        
        return {
            'average_rating': float(average_rating) if average_rating else None,
            'total_sites': active_reviews.count(),
            'total_review_count': total_review_count,
            'reviews': reviews_data
        }