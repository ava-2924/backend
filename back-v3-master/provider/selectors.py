from accommodations.models import Hotel, HotelRoomType, HotelImage, Amenity, RoomType
from .models import ProviderHotelOffering
from datetime import datetime, date, timedelta
from django.shortcuts import get_object_or_404
from django.core.paginator import Paginator
from django.db.models import Q, Prefetch, Min
from locations.models import City, Neighborhood

def hotel_list_by_city(city_name: str, check_in: str = None, check_out: str = None) -> list[Hotel]:
    qs = Hotel.objects.filter(city__name=city_name)
    if check_in and check_out:
        # Filter by provider offerings instead of room availability
        qs = qs.filter(
            provider_offerings__start_date__lte=check_out,
            provider_offerings__end_date__gte=check_in,
            provider_offerings__available_rooms__gt=0,
            provider_offerings__is_active=True
        ).distinct()
    return list(qs)

def get_hotel_room_types_queryset(hotel_id, check_in=None, check_out=None):
    """Retrieve queryset for room types of a specific hotel"""
    hotel = get_object_or_404(Hotel, id=hotel_id)
    queryset = HotelRoomType.objects.filter(hotel=hotel).select_related('room_type')
    
    if check_in and check_out:
        # Filter by provider offerings instead of room availability
        queryset = queryset.filter(
            hotel__provider_offerings__start_date__lte=check_out,
            hotel__provider_offerings__end_date__gte=check_in,
            hotel__provider_offerings__available_rooms__gt=0,
            hotel__provider_offerings__is_active=True
        ).distinct()
    
    return queryset, hotel

def get_hotel_search_queryset(params):
    """Retrieve queryset for hotel search with filters"""
    destination = params['destination']
    rooms_count = params['rooms_count']
    total_guests = params['total_guests']
    amenities = params.get('amenities', '')
    min_rating = params.get('min_rating', 0)
    neighborhoods = params.get('neighborhoods', '')
    page = params.get('page', 1)
    check_in = params.get('check_in')
    check_out = params.get('check_out')
    max_price = params.get('max_price')

    # Build the base queryset with optimizations
    queryset = Hotel.objects.select_related('city', 'neighborhood', 'chain').prefetch_related(
        'amenities',
        'images',
        'hotel_room_types__room_type',
        'provider_offerings'
    )
    
    print(f"DEBUG: Initial hotel count: {queryset.count()}")
    print(f"DEBUG: Total hotels in database: {Hotel.objects.count()}")
    print(f"DEBUG: Cities in database: {list(City.objects.values_list('name', flat=True))}")
    print(f"DEBUG: Amenities in database: {list(Amenity.objects.values_list('name', flat=True))}")
    print(f"DEBUG: Neighborhoods in database: {list(Neighborhood.objects.values_list('name', flat=True))}")
    print(f"DEBUG: Hotel images count: {HotelImage.objects.count()}")
    if Hotel.objects.exists():
        sample_hotel = Hotel.objects.first()
        print(f"DEBUG: Sample hotel '{sample_hotel.name}' has {sample_hotel.images.count()} images")
        if sample_hotel.primary_image:
            print(f"DEBUG: Primary image URL: {sample_hotel.primary_image.image.url}")
        else:
            print(f"DEBUG: No primary image for sample hotel")

    # Filter by destination (city name)
    queryset = queryset.filter(city__name__icontains=destination)
    print(f"DEBUG: After destination filter ({destination}): {queryset.count()}")

    # Filter by minimum rating
    if min_rating > 0:
        queryset = queryset.filter(stars__gte=min_rating)
        print(f"DEBUG: After min_rating filter ({min_rating}): {queryset.count()}")

    # Filter by neighborhoods
    if neighborhoods and neighborhoods.strip():  # Explicitly check for non-empty string
        neighborhood_list = [n.strip() for n in neighborhoods.split(',') if n.strip()]
        if neighborhood_list:  # Ensure the list is not empty
            queryset = queryset.filter(neighborhood__name__in=neighborhood_list)
            print(f"DEBUG: After neighborhoods filter ({neighborhood_list}): {queryset.count()}")

    # Filter by amenities
    if amenities and amenities.strip():  # Explicitly check for non-empty string
        amenity_list = [a.strip() for a in amenities.split(',') if a.strip()]
        if amenity_list:  # Ensure the list is not empty
            queryset = queryset.filter(amenities__name__in=amenity_list).distinct()
            print(f"DEBUG: After amenities filter ({amenity_list}): {queryset.count()}")

    # Filter by room availability and capacity (only if room types exist)
    hotels_with_room_types = queryset.filter(hotel_room_types__isnull=False).exists()
    if hotels_with_room_types:
        # More flexible room filtering - allow hotels that can accommodate guests
        queryset = queryset.filter(
            hotel_room_types__room_type__capacity__gte=total_guests
        )
        print(f"DEBUG: After room capacity filter (guests: {total_guests}): {queryset.count()}")
    else:
        print(f"DEBUG: No room types found, skipping room capacity filter: {queryset.count()}")

    # Filter by availability dates through provider offerings (optional - only if offerings exist)
    if check_in and check_out:
        # Check if there are any provider offerings for the date range
        has_offerings = ProviderHotelOffering.objects.filter(
            start_date__lte=check_out,
            end_date__gte=check_in,
            available_rooms__gt=0,
            is_active=True
        ).exists()
        
        if has_offerings:
            # Only filter by offerings if they exist
            queryset = queryset.filter(
                provider_offerings__start_date__lte=check_out,
                provider_offerings__end_date__gte=check_in,
                provider_offerings__available_rooms__gt=0,
                provider_offerings__is_active=True
            ).distinct()
        # If no offerings exist, return all hotels (no date filtering)

    # Filter by max price if provided (only if provider offerings exist)
    if max_price is not None:
        has_offerings = ProviderHotelOffering.objects.exists()
        if has_offerings:
            queryset = queryset.filter(provider_offerings__price_per_night__lte=max_price)

    # Pagination
    paginator = Paginator(queryset, 20)  # Fixed to 20 hotels per page
    try:
        hotels_page = paginator.page(page)
    except Exception as e:
        raise ValueError(f'Invalid page number: {str(e)}')

    return hotels_page, paginator

def find_nearest_available_dates(destination: str, rooms_count: int, total_guests: int, amenities: str = '', min_rating: float = 0, neighborhoods: str = ''):
    """
    Find the nearest available dates for hotels in a destination.
    Returns a tuple of (check_in_date, check_out_date) or (None, None) if no availability found.
    """
    from datetime import date, timedelta
    
    # Build the base queryset for hotels in the destination
    queryset = Hotel.objects.select_related('city', 'neighborhood', 'chain').prefetch_related(
        'amenities',
        'hotel_room_types__room_type',
        'provider_offerings'
    )
    
    # Filter by destination (city name)
    queryset = queryset.filter(city__name__icontains=destination)
    
    # Filter by minimum rating
    if min_rating > 0:
        queryset = queryset.filter(stars__gte=min_rating)
    
    # Filter by neighborhoods
    if neighborhoods:
        neighborhood_list = [n.strip() for n in neighborhoods.split(',') if n.strip()]
        queryset = queryset.filter(neighborhood__name__in=neighborhood_list)
    
    # Filter by amenities
    if amenities:
        amenity_list = [a.strip() for a in amenities.split(',') if a.strip()]
        queryset = queryset.filter(amenities__name__in=amenity_list).distinct()
    
    # Filter by room capacity (more flexible)
    queryset = queryset.filter(
        hotel_room_types__room_type__capacity__gte=total_guests
    )
    
    # Get all hotels that match the criteria
    hotels = queryset.distinct()
    
    if not hotels.exists():
        return None, None
    
    # Find the earliest available date across all hotels through provider offerings
    today = date.today()
    earliest_availability = None
    
    # Get all provider offerings for hotels in the destination that match criteria
    for hotel in hotels:
        # Get all room types for this hotel with sufficient capacity
        room_types = RoomType.objects.filter(
            hotel_room_types__hotel=hotel,
            capacity__gte=total_guests
        ).distinct()
        
        # Get provider offerings for these room types
        offerings = ProviderHotelOffering.objects.filter(
            hotel=hotel,
            room_type__in=room_types,
            available_rooms__gte=rooms_count,
            is_active=True
        ).order_by('start_date')
        
        for offering in offerings:
            if earliest_availability is None or offering.start_date < earliest_availability:
                earliest_availability = offering.start_date
    
    if earliest_availability is None:
        return None, None
    
    # Set check-in to the earliest available date
    check_in_date = earliest_availability
    
    # Set check-out to 3 days after check-in (as per user's example)
    check_out_date = check_in_date + timedelta(days=3)
    
    return check_in_date, check_out_date