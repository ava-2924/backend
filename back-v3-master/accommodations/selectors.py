from .models import Hotel, RoomAvailability
from datetime import datetime, date, timedelta
from django.shortcuts import get_object_or_404
from django.core.paginator import Paginator
from django.db.models import Q, Prefetch, Min
from .models import Hotel, HotelRoomType, HotelImage, Amenity
from locations.models import City, Neighborhood

def hotel_list_by_city(city_name: str, check_in: str = None, check_out: str = None) -> list[Hotel]:
    qs = Hotel.objects.filter(city__name=city_name)
    if check_in and check_out:
        qs = qs.filter(
            hotel_room_types__availabilities__start_date__lte=check_out,
            hotel_room_types__availabilities__end_date__gte=check_in,
            hotel_room_types__availabilities__available_rooms__gt=0
        ).distinct()
    return list(qs)

def get_hotel_room_types_queryset(hotel_id, check_in=None, check_out=None):
    """Retrieve queryset for room types of a specific hotel"""
    hotel = get_object_or_404(Hotel, id=hotel_id)
    queryset = HotelRoomType.objects.filter(hotel=hotel).select_related('room_type')
    
    if check_in and check_out:
        queryset = queryset.filter(
            availabilities__start_date__lte=check_out,
            availabilities__end_date__gte=check_in,
            availabilities__available_rooms__gt=0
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

    # Build the base queryset with optimizations
    queryset = Hotel.objects.select_related('city', 'neighborhood', 'chain').prefetch_related(
        'amenities',
        'images',
        'hotel_room_types__room_type'
    )

    # Filter by destination (city name)
    queryset = queryset.filter(city__name__icontains=destination)

    # Filter by minimum star rating (not review rating)
    # This filters hotels based on their star rating (stars field: 0-5 stars)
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

    # Filter by room availability and capacity
    queryset = queryset.filter(
        hotel_room_types__room_type__capacity__gte=total_guests,
        hotel_room_types__total_rooms__gte=rooms_count
    )

    # Filter by availability dates
    if check_in and check_out:
        queryset = queryset.filter(
            hotel_room_types__availabilities__start_date__lte=check_out,
            hotel_room_types__availabilities__end_date__gte=check_in,
            hotel_room_types__availabilities__available_rooms__gt=0
        ).distinct()

    # Pagination
    paginator = Paginator(queryset, 20)  # Fixed to 20 hotels per page
    try:
        hotels_page = paginator.page(page)
    except:
        raise ValueError('Invalid page number')
    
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
        'hotel_room_types__availabilities'
    )
    
    # Filter by destination (city name)
    queryset = queryset.filter(city__name__icontains=destination)
    
    # Filter by minimum star rating (not review rating)
    # This filters hotels based on their star rating (stars field: 0-5 stars)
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
    
    # Filter by room capacity and count
    queryset = queryset.filter(
        hotel_room_types__room_type__capacity__gte=total_guests,
        hotel_room_types__total_rooms__gte=rooms_count
    )
    
    # Get all hotels that match the criteria
    hotels = queryset.distinct()
    
    if not hotels.exists():
        return None, None
    
    # Find the earliest available date across all hotels
    today = date.today()
    earliest_availability = None
    
    for hotel in hotels:
        # Get all availabilities for this hotel's room types that meet our criteria
        hotel_room_types = hotel.hotel_room_types.filter(
            room_type__capacity__gte=total_guests,
            total_rooms__gte=rooms_count
        )
        
        for room_type in hotel_room_types:
            # Get availabilities that have enough rooms
            availabilities = room_type.availabilities.filter(
                available_rooms__gte=rooms_count,
                start_date__gte=today  # Only future dates
            ).order_by('start_date')
            
            for availability in availabilities:
                if earliest_availability is None or availability.start_date < earliest_availability:
                    earliest_availability = availability.start_date
    
    if earliest_availability is None:
        return None, None
    
    # Set check-in to the earliest available date
    check_in_date = earliest_availability
    
    # Set check-out to 3 days after check-in (as per user's example)
    check_out_date = check_in_date + timedelta(days=3)
    
    return check_in_date, check_out_date