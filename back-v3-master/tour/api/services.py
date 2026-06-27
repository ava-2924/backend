# tour/services.py
"""
Services for tour-related business logic.
Services handle complex business logic and data transformations.
"""
from typing import List, Dict, Optional, Tuple
import jdatetime

from tour.models import (
    TourPackage, Departure, HotelOption, HotelOptionRoomType
)
from accommodations.models import Hotel
from core.utils import PERSIAN_MONTH_NAMES


# Persian translations for meal plans
MEAL_PLAN_PERSIAN = {
    'RO': 'فقط اتاق',
    'BB': 'صبحانه',
    'HB': 'نیمه پانسیون',
    'FB': 'تمام پانسیون',
    'AI': 'همه چیز شامل'
}

SORT_OPTIONS = [
    {"key": "low_to_high", "value": "کم به زیاد"},
    {"key": "high_to_low", "value": "زیاد به کم"},
    {"key": "popularrating", "value": "محبوب‌ترین"}
]


def calculate_nights_from_departure(departure: Departure) -> int:
    """Calculate number of nights from departure dates."""
    if not departure.return_date_jalali:
        return 1
    
    try:
        dep_parts = departure.departure_date_jalali.split('-')
        ret_parts = departure.return_date_jalali.split('-')
        if len(dep_parts) == 3 and len(ret_parts) == 3:
            dep_jalali = jdatetime.date(int(dep_parts[0]), int(dep_parts[1]), int(dep_parts[2]))
            ret_jalali = jdatetime.date(int(ret_parts[0]), int(ret_parts[1]), int(ret_parts[2]))
            return (ret_jalali - dep_jalali).days
    except (ValueError, IndexError):
        pass
    
    return 1


def format_time_range(departure: Departure, nights: int) -> Optional[Dict[str, any]]:
    """Format time range data from departure."""
    if not departure.departure_date_jalali or not departure.return_date_jalali:
        return {"duration": nights}
    
    try:
        dep_parts = departure.departure_date_jalali.split('-')
        ret_parts = departure.return_date_jalali.split('-')
        
        if len(dep_parts) == 3 and len(ret_parts) == 3:
            dep_jalali = jdatetime.date(int(dep_parts[0]), int(dep_parts[1]), int(dep_parts[2]))
            ret_jalali = jdatetime.date(int(ret_parts[0]), int(ret_parts[1]), int(ret_parts[2]))
            
            dep_day = dep_jalali.day
            dep_month_name = PERSIAN_MONTH_NAMES.get(dep_jalali.month, '')
            departure_formatted = f"{dep_day} {dep_month_name}"
            
            ret_day = ret_jalali.day
            ret_month_name = PERSIAN_MONTH_NAMES.get(ret_jalali.month, '')
            end_date_formatted = f"{ret_day} {ret_month_name}"
            
            return {
                "departure_date": departure_formatted,
                "end_date": end_date_formatted,
                "duration": nights
            }
    except (ValueError, IndexError):
        pass
    
    return {"duration": nights}


def calculate_room_price(
    room: Dict,
    base_price_per_night: int,
    nights: int,
    child_with_bed_price: int,
    infant_price: int = 0,
    child_without_bed_price: int = 0
) -> int:
    """Calculate total price for a single room.
    
    Note: base_price_per_night is per adult per night, so it should be multiplied by number of adults.
    """
    adults = room.get("adults", 0)
    children_with_bed = [c for c in room.get("children", []) if c.get("age", 0) >= 2]
    infants = [c for c in room.get("children", []) if c.get("age", 0) < 2]
    children_without_bed = room.get("children_without_bed", 0)
    
    # Base price is per adult per night, so multiply by adults and nights
    total = base_price_per_night * adults * nights
    total += len(children_with_bed) * child_with_bed_price * nights
    total += len(infants) * infant_price * nights
    total += children_without_bed * child_without_bed_price * nights
    
    return total


def build_hotel_result(
    hotel: Hotel,
    hotel_option: HotelOption,
    package_id: int,
    rooms: List[Dict],
    request,
    departure: Optional[Departure] = None
) -> Dict:
    """Build hotel search result with all necessary data."""
    from tour.models import TourPackage, TourPackageAgencyService
    
    # Calculate nights
    nights = 1
    time_range_result = None
    if departure:
        nights = calculate_nights_from_departure(departure)
        time_range_result = format_time_range(departure, nights)
    else:
        time_range_result = {"duration": nights}
    
    # Find the least expensive room arrangement price per night (like tour/hotel/room/v2)
    price_per_night = find_least_expensive_room_arrangement_price(
        hotel_option,
        rooms,
        nights
    )
    
    if price_per_night is None:
        return None
    
    # Calculate total price as price_per_night × nights
    total_price = price_per_night * nights
    
    total_rooms = len(rooms)
    total_adults = sum(room["adults"] for room in rooms)
    total_children = sum(len(room.get("children", [])) for room in rooms)
    
    # Get images
    image_urls, primary_image_url = _get_hotel_images(hotel, request)
    
    # Get external ratings
    external_ratings, avg_rating = _get_external_ratings(hotel)
    
    # Get tags
    tag_names = list(hotel.tags.values_list("name", flat=True))
    
    # Get city slug - city should be loaded via select_related
    city_slug = ""
    if hotel.city:
        try:
            city_slug = getattr(hotel.city, 'slug', '')
        except (AttributeError, Exception):
            city_slug = ""
    
    # Get amenity names - iterate over prefetched amenities
    # With prefetch_related("amenities"), .all() uses cached prefetched data
    amenity_names = [amenity.name for amenity in hotel.amenities.all()]
    
    # Get SEO
    seo = {
        "title": hotel.seo_title or f"هتل {hotel.name}",
        "description": hotel.seo_description or f"هتل {hotel.name}",
        "keywords": hotel.seo_keywords or [f"هتل {hotel.name}"]
    }
    
    # Get provider
    try:
        package = TourPackage.objects.select_related('agency').get(id=package_id)
        providers = [package.agency.name] if package.agency else []
    except TourPackage.DoesNotExist:
        providers = []
        package = None
    
    # Get agency services
    agency_services_list = []
    if package:
        package_agency_services = TourPackageAgencyService.objects.filter(
            tour_package_id=package_id,
            show_in_hotel_search_api=True
        ).select_related('agency_service')
        
        agency_services_list = [
            {"name": pas.agency_service.name}
            for pas in package_agency_services
            if pas.agency_service
        ]
    
    # Get meal plan
    meal_plan = None
    if hotel_option.meal_service:
        meal_plan = MEAL_PLAN_PERSIAN.get(
            hotel_option.meal_service, 
            hotel_option.meal_service
        )
    
    return {
        "id": hotel_option.id,
        "name": hotel.name,
        "city": hotel.city.name if hotel.city else "",
        "city_slug": city_slug,
        "stars": hotel.stars,
        "primary_image": primary_image_url,
        "images": image_urls,
        "external_ratings": external_ratings,
        "tags": tag_names,
        "amenities": amenity_names,
        "seo": seo,
        "sponsored": False,
        "refundable": True,
        "lat": str(hotel.latitude) if hotel.latitude else None,
        "lng": str(hotel.longitude) if hotel.longitude else None,
        "currency": hotel.currency or "تومان",
        "price_per_night": price_per_night,
        "total_price": {
            "base_price": total_price,
            "price_per_night": price_per_night,
            "nights": nights,
            "rooms": total_rooms,
            "adults": total_adults,
            "children": total_children,
            "currency": hotel.currency or "تومان"
        },
        "providers": providers,
        "time_range": time_range_result,
        "agency_services": agency_services_list,
        "meal_plan": meal_plan,
        "_avg_rating": avg_rating
    }


def _get_hotel_images(hotel: Hotel, request) -> Tuple[List[str], Optional[str]]:
    """Get hotel images with primary image."""
    images = hotel.images.all()[:5]
    image_urls = []
    primary_image_url = None
    
    for img in images:
        try:
            if img.optimized_image:
                url = request.build_absolute_uri(img.optimized_image.url)
            elif img.image:
                url = request.build_absolute_uri(img.image.url)
            else:
                continue
            image_urls.append(url)
            if img.is_primary:
                primary_image_url = url
        except Exception:
            continue
    
    return image_urls, primary_image_url


def _get_external_ratings(hotel: Hotel) -> Tuple[Dict, Optional[float]]:
    """Get external ratings data."""
    reviews = hotel.external_reviews.filter(is_active=True)
    reviews_data = []
    total_review_count = 0
    
    for review in reviews:
        reviews_data.append({
            "site_name": review.site_name,
            "rating": float(review.rating),
            "review_count": review.review_count
        })
        total_review_count += review.review_count
    
    avg_rating = None
    if reviews.exists():
        avg_rating = float(sum(r.rating for r in reviews) / reviews.count())
    
    external_ratings = {
        "average_rating": round(avg_rating, 1) if avg_rating else None,
        "total_sites": reviews.count(),
        "total_review_count": total_review_count,
        "reviews": reviews_data
    }
    
    return external_ratings, avg_rating


def sort_hotel_results(results: List[Dict], sort_by: str) -> List[Dict]:
    """Sort hotel results based on sort_by parameter."""
    if sort_by == "popularrating":
        results.sort(
            key=lambda x: x["_avg_rating"] if x["_avg_rating"] is not None else -1,
            reverse=True
        )
    elif sort_by == "low_to_high":
        results.sort(key=lambda x: x["price_per_night"])
    else:  # high_to_low
        results.sort(key=lambda x: x["price_per_night"], reverse=True)
    
    # Remove temporary sorting field
    for result in results:
        result.pop("_avg_rating", None)
    
    return results


def filter_results_by_price(
    results: List[Dict],
    min_price: Optional[int],
    max_price: Optional[int]
) -> List[Dict]:
    """Filter results by price range."""
    filtered = []
    for result in results:
        price = result["price_per_night"]
        if min_price is not None and price < min_price:
            continue
        if max_price is not None and price > max_price:
            continue
        filtered.append(result)
    return filtered


def build_filters_data(
    providers: List[Dict],
    agency_services: List[Dict],
    durations: List[Dict],
    meal_plans: List[Dict],
    price_range: Dict
) -> Dict:
    """Build filters data structure."""
    return {
        "providers": providers,
        "agency_services": agency_services,
        "durations": durations,
        "meal_plans": meal_plans,
        "price_range": price_range,
        "sort_by": SORT_OPTIONS
    }


def format_meal_plans(meal_plan_codes: set) -> List[Dict[str, str]]:
    """Format meal plan codes to key-value pairs."""
    return sorted([
        {"key": code, "value": MEAL_PLAN_PERSIAN.get(code, code)}
        for code in meal_plan_codes
    ], key=lambda x: x["value"])


def build_room_option(
    hotel_option_room_type: HotelOptionRoomType,
    room: Dict,
    nights: int,
    package_id: Optional[int],
    departure_id: Optional[int]
) -> Optional[Dict]:
    """Build room option data for a specific room arrangement."""
    room_type = hotel_option_room_type.room_type
    hotel_option = hotel_option_room_type.hotel_option
    
    room_adults = room["adults"]
    room_children = room.get("children", [])
    children_with_bed = [c for c in room_children if c.get("age", 0) >= 2]
    infants = [c for c in room_children if c.get("age", 0) < 2]
    
    # Check if this arrangement fits the room type
    # Use sum of max_children_with_bed and max_children_without_bed for total children capacity
    # Fallback to max_children if new fields are not set (backward compatibility)
    max_children_total = (
        (room_type.max_children_with_bed + room_type.max_children_without_bed)
        if hasattr(room_type, 'max_children_with_bed') and hasattr(room_type, 'max_children_without_bed')
        else (room_type.max_children or 0)
    )
    if (room_adults > room_type.max_adults or 
        len(children_with_bed) > max_children_total or
        len(infants) > room_type.max_infants):
        return None
    
    # Calculate total price
    total_price = calculate_room_price(
        room,
        hotel_option_room_type.base_price_irr,
        nights,
        hotel_option.child_with_bed_irr,
        hotel_option.infant_irr,
        hotel_option.child_without_bed_irr
    )
    
    # Build arrangement message
    arrangement_message = _build_arrangement_message(
        room_adults,
        len(children_with_bed),
        len(infants)
    )
    
    # Get stop ID
    stop_id = hotel_option.stop.id if hotel_option.stop else None
    
    return {
        "hotel_option_id": hotel_option.id,
        "hotel_option_room_type_id": hotel_option_room_type.id,
        "package_id": package_id,
        "departure_id": departure_id,
        "room_type": {
            "name": room_type.name,
            "capacity": room_type.capacity,
            "bed_configuration": room_type.bed_configuration,
            "room_amenities": room_type.room_amenities or {}
        },
        "total_price": total_price,
        "message": arrangement_message
    }


def room_fits_room_type(room: Dict, hotel_option_room_type: HotelOptionRoomType) -> bool:
    """Check if a room (with adults/children) fits a room type's capacity constraints."""
    room_type = hotel_option_room_type.room_type
    
    room_adults = room["adults"]
    room_children = room.get("children", [])
    children_with_bed = [c for c in room_children if c.get("age", 0) >= 2]
    infants = [c for c in room_children if c.get("age", 0) < 2]
    
    # Use sum of max_children_with_bed and max_children_without_bed for total children capacity
    # Fallback to max_children if new fields are not set (backward compatibility)
    max_children_total = (
        (room_type.max_children_with_bed + room_type.max_children_without_bed)
        if hasattr(room_type, 'max_children_with_bed') and hasattr(room_type, 'max_children_without_bed')
        else (room_type.max_children or 0)
    )
    return (
        room_adults <= room_type.max_adults and
        len(children_with_bed) <= max_children_total and
        len(infants) <= room_type.max_infants
    )


def find_least_expensive_room_arrangement_price(
    hotel_option: HotelOption,
    rooms: List[Dict],
    nights: int
) -> Optional[float]:
    """Find the least expensive room arrangement price per night for given rooms.
    
    This matches the logic used in tour/hotel/room/v2 to find the best price.
    Returns the price per night (not total for all nights).
    """
    from itertools import product
    
    # Get all available room types for this hotel option
    available_room_types = hotel_option.room_types.all()
    if not available_room_types.exists():
        return None
    
    # Find valid room type arrangements for each input room
    valid_room_types_per_input_room = []
    for room in rooms:
        valid_types = []
        for hotel_option_room_type in available_room_types:
            if room_fits_room_type(room, hotel_option_room_type):
                valid_types.append(hotel_option_room_type)
        if not valid_types:
            # If no valid room type for a room, return None
            return None
        valid_room_types_per_input_room.append(valid_types)
    
    # Generate all combinations of room type assignments
    min_price_per_night = None
    
    for arrangement in product(*valid_room_types_per_input_room):
        # Calculate total price for this arrangement
        total_price_for_all_nights = 0
        
        for hotel_option_room_type, room in zip(arrangement, rooms):
            room_price = calculate_room_price(
                room,
                hotel_option_room_type.base_price_irr,
                nights,
                hotel_option.child_with_bed_irr,
                hotel_option.infant_irr,
                hotel_option.child_without_bed_irr
            )
            total_price_for_all_nights += room_price
        
        # Calculate price per night
        price_per_night = total_price_for_all_nights / nights if nights > 0 else 0
        
        # Track minimum
        if min_price_per_night is None or price_per_night < min_price_per_night:
            min_price_per_night = price_per_night
    
    return min_price_per_night


def build_complete_room_option(
    hotel_option: HotelOption,
    arrangement: Tuple[HotelOptionRoomType, ...],
    rooms: List[Dict],
    nights: int,
    package_id: Optional[int],
    departure_id: Optional[int]
) -> Optional[Dict]:
    """Build a complete room option with grouped room types and counts.
    
    Args:
        hotel_option: The hotel option
        arrangement: Tuple of hotel_option_room_types, one for each input room
        rooms: List of room dictionaries (input rooms)
        nights: Number of nights
        package_id: Package ID
        departure_id: Departure ID
    
    Returns:
        A room option dictionary with room_types array (plural) containing grouped types with counts
    """
    
    if len(arrangement) != len(rooms):
        return None
    
    # All room types in an arrangement should belong to the same hotel_option
    # Use the hotel_option from the first room type for consistency
    hotel_option_for_pricing = arrangement[0].hotel_option if arrangement else hotel_option
    
    # Calculate total price for the entire arrangement
    total_price = 0
    room_types_list = []
    
    # Group room types by their characteristics (capacity, name, etc.)
    # Use a tuple of (capacity, name, bed_configuration) as the key for grouping
    room_type_groups = {}
    
    for i, (hotel_option_room_type, room) in enumerate(zip(arrangement, rooms)):
        room_type = hotel_option_room_type.room_type
        
        # Calculate price for this room
        room_price = calculate_room_price(
            room,
            hotel_option_room_type.base_price_irr,
            nights,
            hotel_option_for_pricing.child_with_bed_irr,
            hotel_option_for_pricing.infant_irr,
            hotel_option_for_pricing.child_without_bed_irr
        )
        total_price += room_price
        
        # Create a key for grouping similar room types
        # Group by capacity to match user's requirement
        group_key = (
            room_type.capacity,
            room_type.name,
            room_type.bed_configuration
        )
        
        if group_key not in room_type_groups:
            room_type_groups[group_key] = {
                'hotel_option_room_type': hotel_option_room_type,
                'room_type': room_type,
                'count': 0,
                'total_price_for_type': 0
            }
        
        room_type_groups[group_key]['count'] += 1
        room_type_groups[group_key]['total_price_for_type'] += room_price
    
    # Build room_types array with counts
    for group_data in room_type_groups.values():
        room_type_data = {
            "name": group_data['room_type'].name,
            "bed_configuration": group_data['room_type'].bed_configuration,
            "count": group_data['count'],
            "hotel_option_room_type_id": group_data['hotel_option_room_type'].id
        }
        room_types_list.append(room_type_data)
    
    # Sort by count (descending) for consistent output
    room_types_list.sort(key=lambda x: -x['count'])
    
    # Calculate totals for message
    total_adults = sum(room["adults"] for room in rooms)
    total_children_with_bed = 0
    total_children_without_bed = 0
    total_infants = 0
    total_room_base_price = 0
    total_children_price = 0
    total_children_without_bed_price = 0
    total_infants_price = 0
    
    # Group adults by room type to show different prices for different room types
    # Key: (base_price_irr, room_type_name) to group adults with same price per room type
    adults_by_room_type = {}
    
    for hotel_option_room_type, room in zip(arrangement, rooms):
        room_adults = room.get("adults", 0)
        room_children = room.get("children", [])
        children_with_bed = [c for c in room_children if c.get("age", 0) >= 2]
        infants = [c for c in room_children if c.get("age", 0) < 2]
        children_without_bed = room.get("children_without_bed", 0)
        
        total_children_with_bed += len(children_with_bed)
        total_children_without_bed += children_without_bed
        total_infants += len(infants)
        
        # Calculate base room price: base_price is per adult per night, so multiply by adults and nights
        base_price = hotel_option_room_type.base_price_irr * room_adults * nights
        total_room_base_price += base_price
        
        # Group adults by room type base price
        room_type_key = (hotel_option_room_type.base_price_irr, hotel_option_room_type.room_type.name)
        if room_type_key not in adults_by_room_type:
            adults_by_room_type[room_type_key] = {
                'adults_count': 0,
                'base_price_per_adult_per_night': hotel_option_room_type.base_price_irr,
                'room_type_name': hotel_option_room_type.room_type.name
            }
        adults_by_room_type[room_type_key]['adults_count'] += room_adults
        
        # Calculate children with bed price
        children_price = len(children_with_bed) * hotel_option_for_pricing.child_with_bed_irr * nights
        total_children_price += children_price
        
        # Calculate children without bed price
        children_without_bed_price = children_without_bed * hotel_option_for_pricing.child_without_bed_irr * nights
        total_children_without_bed_price += children_without_bed_price
        
        # Calculate infants price
        infants_price = len(infants) * hotel_option_for_pricing.infant_irr * nights
        total_infants_price += infants_price
    
    # Convert adults_by_room_type to a list for message generation
    adults_groups = [
        {
            'adults_count': group['adults_count'],
            'base_price_per_adult_per_night': group['base_price_per_adult_per_night'],
            'room_type_name': group['room_type_name']
        }
        for group in adults_by_room_type.values()
    ]
    
    # Child and infant prices are at hotel_option level, so use direct values
    child_with_bed_price_per_night = (
        hotel_option_for_pricing.child_with_bed_irr
        if hotel_option_for_pricing.child_with_bed_irr else 0
    )
    
    child_without_bed_price_per_night = (
        hotel_option_for_pricing.child_without_bed_irr
        if hotel_option_for_pricing.child_without_bed_irr else 0
    )
    
    infant_price_per_night = (
        hotel_option_for_pricing.infant_irr
        if hotel_option_for_pricing.infant_irr else 0
    )
    
    # Calculate price per night for all persons (not total for all nights)
    price_per_night_for_all_persons = 0
    if nights > 0:
        price_per_night_for_all_persons = (
            (total_room_base_price / nights) +
            (total_children_price / nights) +
            (total_children_without_bed_price / nights) +
            (total_infants_price / nights)
        )
    
    # Build message with counts and prices (per night, not total)
    message = _build_complete_arrangement_message(
        total_adults,
        total_children_with_bed,
        total_children_without_bed,
        total_infants,
        nights,
        total_room_base_price,
        total_children_price,
        total_children_without_bed_price,
        total_infants_price,
        adults_groups,
        hotel_option_for_pricing.child_with_bed_irr,
        hotel_option_for_pricing.child_without_bed_irr,
        hotel_option_for_pricing.infant_irr
    )
    
    # Calculate price per night (price of all passengers per night)
    price_pernight = price_per_night_for_all_persons
    
    # Calculate total price (price per night multiplied by duration nights)
    total_price = price_pernight * nights
    
    result = {
        "hotel_option_id": hotel_option.id,
        "package_id": package_id,
        "departure_id": departure_id,
        "room_types": room_types_list,
        "price_pernight": price_pernight,  # Price of all passengers per night
        "total_price": total_price,  # Price per night multiplied by duration nights
        "message": message
    }
    
    return result


def _build_complete_arrangement_message(
    total_adults: int,
    total_children_with_bed: int,
    total_children_without_bed: int,
    total_infants: int,
    nights: int,
    total_room_base_price: int,
    total_children_price: int,
    total_children_without_bed_price: int,
    total_infants_price: int,
    adults_groups: List[Dict],
    child_with_bed_price_per_night: float,
    child_without_bed_price_per_night: float,
    infant_price_per_night: float
) -> str:
    """Build Persian arrangement message with detailed price breakdown.
    
    Shows how the price is calculated:
    - Base price per adult per night grouped by room type (multiplied by adults × nights)
    - Children with bed price per night
    - Children without bed price per night
    - Infant price per night
    
    Args:
        adults_groups: List of dicts with 'adults_count', 'base_price_per_adult_per_night', and 'room_type_name'
    """
    message_parts = []
    
    # Calculate total price per night for all adults
    total_adults_price_per_night = 0
    
    # Add adults with per-night price breakdown, grouped by room type
    if total_adults > 0 and adults_groups:
        adults_text_parts = []
        for group in adults_groups:
            adults_count = group['adults_count']
            base_price_per_night = group['base_price_per_adult_per_night']
            room_type_name = group.get('room_type_name', '')
            
            if adults_count > 0 and base_price_per_night > 0:
                group_price_per_night = base_price_per_night * adults_count
                total_adults_price_per_night += group_price_per_night
                
                formatted_base_price = f"{int(base_price_per_night):,}"
                formatted_group_total = f"{int(group_price_per_night):,}"
                
                # Build text for this group
                if adults_count == 1:
                    group_text = "یک بزرگسال"
                else:
                    group_text = f"{adults_count} بزرگسال"
                
                # Add room type name in parentheses if available
                if room_type_name:
                    group_text += f" ({room_type_name})"
                
                # Add price breakdown
                group_text += (
                    f" (قیمت پایه هر بزرگسال در هر شب: {formatted_base_price} تومان × {adults_count} بزرگسال = {formatted_group_total} تومان)"
                )
                
                adults_text_parts.append(group_text)
        
        # Join all adult groups
        if adults_text_parts:
            message_parts.extend(adults_text_parts)
    
    # Calculate price per night for children with bed
    children_with_bed_price_per_night = child_with_bed_price_per_night * total_children_with_bed if total_children_with_bed > 0 and child_with_bed_price_per_night > 0 else 0
    
    # Show children with bed with per-night price breakdown
    if total_children_with_bed > 0:
        children_text = (
            f"{total_children_with_bed} کودک با تخت" if total_children_with_bed > 1 
            else "یک کودک با تخت"
        )
        if children_with_bed_price_per_night > 0:
            formatted_price_per_night = f"{int(child_with_bed_price_per_night):,}"
            formatted_total_per_night = f"{int(children_with_bed_price_per_night):,}"
            children_text += (
                f" (قیمت هر کودک با تخت در هر شب: {formatted_price_per_night} تومان × {total_children_with_bed} کودک = {formatted_total_per_night} تومان)"
            )
        message_parts.append(children_text)
    
    # Calculate price per night for children without bed
    children_without_bed_price_per_night = child_without_bed_price_per_night * total_children_without_bed if total_children_without_bed > 0 and child_without_bed_price_per_night > 0 else 0
    
    # Show children without bed with per-night price breakdown
    if total_children_without_bed > 0:
        children_without_bed_text = (
            f"{total_children_without_bed} کودک بدون تخت" if total_children_without_bed > 1 
            else "یک کودک بدون تخت"
        )
        if children_without_bed_price_per_night > 0:
            formatted_price_per_night = f"{int(child_without_bed_price_per_night):,}"
            formatted_total_per_night = f"{int(children_without_bed_price_per_night):,}"
            children_without_bed_text += (
                f" (قیمت هر کودک بدون تخت در هر شب: {formatted_price_per_night} تومان × {total_children_without_bed} کودک = {formatted_total_per_night} تومان)"
            )
        message_parts.append(children_without_bed_text)
    
    # Calculate price per night for infants
    infants_price_per_night = infant_price_per_night * total_infants if total_infants > 0 and infant_price_per_night > 0 else 0
    
    # Show infants with per-night price breakdown
    if total_infants > 0:
        infants_text = f"{total_infants} نوزاد" if total_infants > 1 else "یک نوزاد"
        if infants_price_per_night > 0:
            formatted_price_per_night = f"{int(infant_price_per_night):,}"
            formatted_total_per_night = f"{int(infants_price_per_night):,}"
            infants_text += (
                f" (قیمت هر نوزاد در هر شب: {formatted_price_per_night} تومان × {total_infants} نوزاد = {formatted_total_per_night} تومان)"
            )
        message_parts.append(infants_text)
    
    # Calculate and add total price per night for all persons
    total_price_per_night = (
        total_adults_price_per_night +
        children_with_bed_price_per_night +
        children_without_bed_price_per_night +
        infants_price_per_night
    )
    
    if total_price_per_night > 0:
        formatted_total_per_night = f"{int(total_price_per_night):,}"
        message_parts.append(f"جمع کل قیمت برای همه افراد در هر شب: {formatted_total_per_night} تومان")
    
    return " | ".join(message_parts) if message_parts else ""


def _build_arrangement_message(adults: int, children_with_bed: int, infants: int) -> str:
    """Build Persian arrangement message."""
    message_parts = []
    
    if adults > 0:
        message_parts.append("یک بزرگسال" if adults == 1 else f"{adults} بزرگسال")
    
    if children_with_bed > 0:
        message_parts.append(
            "یک کودک با تخت" if children_with_bed == 1 
            else f"{children_with_bed} کودک با تخت"
        )
    
    if infants > 0:
        message_parts.append("یک نوزاد" if infants == 1 else f"{infants} نوزاد")
    
    return " و ".join(message_parts) if message_parts else ""


def build_flight_options_response(
    flight_options,
    hotel_option_room_type: HotelOptionRoomType,
    package: TourPackage,
    departure: Departure,
    nights: int
) -> Dict:
    """Build complete flight options response."""
    # Build flight options data
    flight_options_data = []
    for flight_option in flight_options:
        routes_data = []
        for route in flight_option.routes.all():
            departure_time_str = None
            if route.departure_time:
                departure_time_str = route.departure_time.strftime('%H:%M')
            
            route_data = {
                'route_id': route.id,
                'flight_number': route.route_number or "",
                'airline_name': route.company.name if route.company else "",
                'airline_code': route.company.code if route.company else "",
                'origin': route.origin.name if route.origin else "",
                'destination': route.destination.name if route.destination else "",
                'departure_time': departure_time_str,
                'duration_minutes': route.duration_minutes or 0,
            }
            routes_data.append(route_data)
        
        flight_data = {
            'id': flight_option.id,
            'routes': routes_data
        }
        flight_options_data.append(flight_data)
    
    # Build package info
    agency_services_list = [
        {'name': service.name}
        for service in package.agency_services.all()
    ]
    
    package_info = {
        'id': package.id,
        'title': package.title,
        'total_nights': package.total_nights,
        'cancelation_policy': package.cancelation_policy,
        'required_documents': package.required_documents,
        'agency_Services': agency_services_list,
        'extra_information': package.extra_information,
        'agency': {
            'id': package.agency.id,
            'name': package.agency.name
        }
    }
    
    # Build hotel section with hotel name only
    hotel_section = {
        'name': ""
    }
    
    if hotel_option_room_type and hotel_option_room_type.hotel_option and hotel_option_room_type.hotel_option.hotel:
        hotel_section['name'] = hotel_option_room_type.hotel_option.hotel.name
    
    return {
        'flight_options': flight_options_data,
        'package': package_info,
        'departure': {
            'id': departure.id,
            'departure_date_jalali': departure.departure_date_jalali,
            'return_date_jalali': departure.return_date_jalali,
        },
        'hotel': hotel_section
    }