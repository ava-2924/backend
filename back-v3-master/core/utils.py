# core/utils.py
import os
import uuid
from django.utils.text import slugify
from autoslug.utils import slugify as autoslug_slugify
from PIL import Image
import requests
import blurhash
from io import BytesIO
import jdatetime


def rename_image(instance, filename):
    """Rename uploaded images to a unique, SEO-friendly path.

    Effect: Prevents filename conflicts in media storage (e.g., for tour photos or hotel images)
    by generating a path like 'hotelimages/hotel-123.jpg'. This improves
    organization in your marketplace's media/ dir and avoids overwrites during bulk uploads.

    Args:
        instance: The model instance (e.g., Hotel) uploading the image.
        filename: Original filename (e.g., 'hotel.jpg').

    Returns:
        str: New upload path.
    """
    ext = filename.split('.')[-1]
    # Generate a shorter, more readable filename
    hotel_id = getattr(instance, 'id', 'unknown')
    timestamp = str(uuid.uuid4())[:8]  # Use only first 8 characters of UUID
    return f"hotelimages/hotel-{hotel_id}-{timestamp}.{ext}"


def generate_slug(value, max_length=50):
    """Generate a URL-friendly slug from a string value.

    Effect: Creates clean, unique slugs for models like tags or tours (e.g., 'Paris Tour' -> 'paris-tour'),
    ensuring database uniqueness and better SEO for attraction detail pages in your TripAdvisor-like section.

    Args:
        value (str): Input string to slugify (e.g., tour name).
        max_length (int, optional): Max slug length. Defaults to 50.

    Returns:
        str: Slugified string.
    """
    return autoslug_slugify(value)[:max_length]


def geocode_location(address: str, api_key: str = None):
    """Geocode an address to lat/lng coordinates using Nominatim (free API).

    Effect: Enriches location models (e.g., cities for flight routes or hotel searches) with geo-data,
    enabling map integrations (Leaflet in static/) and distance-based tour filtering in your marketplace.
    No side effects; fails gracefully if API unavailable.

    Args:
        address (str): Address to geocode (e.g., 'Paris, France').
        api_key (str, optional): For paid APIs like Google; ignored for Nominatim.

    Returns:
        dict: {'lat': float, 'lng': float, 'display_name': str} or None on failure.
    """
    # For production, use Google Maps API with key from .env
    url = f"https://nominatim.openstreetmap.org/search?q={address}&format=json&limit=1"
    try:
        response = requests.get(url, headers={'User-Agent': 'TravelProject/1.0'})
        data = response.json()
        if data:
            return {
                'lat': float(data[0]['lat']),
                'lng': float(data[0]['lon']),
                'display_name': data[0]['display_name']
            }
        return None
    except Exception:
        return None  # Fallback; log in prod


def generate_blurhash(image_path: str):
    """Generate a compact blurhash string for an image file.

    Effect: Creates a placeholder hash for low-res image previews (e.g., attraction thumbnails
    in tour lists), improving perceived load times in your frontend. Triggers via signals on save,
    storing in model's blurhash field without altering the original image.

    Args:
        image_path (str): Full path to the image file.

    Returns:
        str: Blurhash string (e.g., 'UHR~S~W=ofM{ofM{ofM{ofM{ofM{') or None on error.
    """
    try:
        with Image.open(image_path) as img:
            # Convert to RGB if necessary (WebP, PNG with transparency, etc.)
            if img.mode in ('RGBA', 'LA', 'P'):
                # Create a white background for transparent images
                background = Image.new('RGB', img.size, (255, 255, 255))
                if img.mode == 'P':
                    img = img.convert('RGBA')
                background.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
                img = background
            elif img.mode != 'RGB':
                img = img.convert('RGB')
            
            # Resize for faster hash (64x64 recommended)
            img_resized = img.resize((64, 64), Image.Resampling.LANCZOS)
            
            # Convert to RGB array for blurhash
            rgb_array = list(img_resized.getdata())
            width, height = img_resized.size
            
            # Generate blurhash using the correct API
            # Try different parameter combinations based on the library version
            try:
                # First try with component counts as keyword arguments
                hash_str = blurhash.encode(rgb_array, width, height, x_components=4, y_components=3)
                return hash_str
            except TypeError:
                try:
                    # Try with positional arguments
                    hash_str = blurhash.encode(rgb_array, width, height, 4, 3)
                    return hash_str
                except TypeError:
                    # Try with just RGB array and dimensions
                    hash_str = blurhash.encode(rgb_array, width, height)
                    return hash_str
    except Exception as e:
        print(f"DEBUG: Error generating blurhash for {image_path}: {e}")
        return None


# Persian month names mapping
PERSIAN_MONTH_NAMES = {
    1: 'فروردین',
    2: 'اردیبهشت',
    3: 'خرداد',
    4: 'تیر',
    5: 'مرداد',
    6: 'شهریور',
    7: 'مهر',
    8: 'آبان',
    9: 'آذر',
    10: 'دی',
    11: 'بهمن',
    12: 'اسفند'
}


def format_jalali_date_for_time_range(gregorian_date):
    """Convert a Gregorian date to Jalali format for time range display.
    
    Effect: Converts a Gregorian date to Jalali calendar format and returns
    a dictionary with key (Jalali date string) and value (day + Persian month name).
    Format: {"1404-09-10": "10 آذر"}
    
    Args:
        gregorian_date: A date object (Gregorian calendar).
    
    Returns:
        dict: A dictionary with Jalali date as key and formatted Persian date as value.
    """
    if not gregorian_date:
        return None
    
    # Convert Gregorian to Jalali
    jalali_date = jdatetime.date.fromgregorian(date=gregorian_date)
    
    # Format key: "YYYY-MM-DD"
    key = jalali_date.strftime('%Y-%m-%d')
    
    # Format value: "DD MonthName" (e.g., "10 آذر")
    day = jalali_date.day
    month_name = PERSIAN_MONTH_NAMES.get(jalali_date.month, '')
    value = f"{day} {month_name}"
    
    return {key: value}


def format_jalali_date_value_only(gregorian_date):
    """Convert a Gregorian date to Jalali format and return only the formatted value.
    
    Effect: Converts a Gregorian date to Jalali calendar format and returns
    only the formatted Persian date string (e.g., "10 آذر").
    
    Args:
        gregorian_date: A date object (Gregorian calendar).
    
    Returns:
        str: Formatted Persian date string (e.g., "10 آذر").
    """
    if not gregorian_date:
        return None
    
    # Convert Gregorian to Jalali
    jalali_date = jdatetime.date.fromgregorian(date=gregorian_date)
    
    # Format value: "DD MonthName" (e.g., "10 آذر")
    day = jalali_date.day
    month_name = PERSIAN_MONTH_NAMES.get(jalali_date.month, '')
    return f"{day} {month_name}"