# tour/selectors.py
"""
Selectors for tour-related data retrieval.
Selectors are responsible for fetching and filtering data from the database.
"""
from typing import List, Dict, Optional, Set, Tuple
from django.db.models import QuerySet, Q
from django.utils.text import slugify

from tour.models import (
    Departure, TourPackage, TourPackageStop, HotelOption, 
    HotelOptionRoomType, FlightOption, AgencyService, 
    TourPackageAgencyService, Agency
)
from accommodations.models import Hotel


def get_packages_by_origin_destination(origin: str, destination: str) -> QuerySet[TourPackage]:
    """Get tour packages filtered by origin and destination."""
    return TourPackage.objects.select_related("agency").prefetch_related(
        "origin", "stops__destination"
    ).filter(
        origin__name__icontains=origin,
        stops__destination__name__icontains=destination
    ).distinct()


def get_departures_by_packages_and_date(
    packages: QuerySet[TourPackage], 
    departure_date: str
) -> QuerySet[Departure]:
    """Get departures for given packages and date."""
    return Departure.objects.filter(
        flight_option__package__in=packages,
        departure_date_jalali=departure_date
    ).select_related(
        "flight_option", 
        "flight_option__package", 
        "flight_option__package__agency"
    ).distinct()


def get_hotel_options_by_packages(package_ids: List[int]) -> QuerySet[HotelOption]:
    """Get hotel options for given package IDs with related data."""
    return HotelOption.objects.filter(
        stop__package_id__in=package_ids
    ).select_related(
        "hotel", "hotel__city", "stop", "stop__package__agency"
    ).prefetch_related(
        "hotel__images", 
        "hotel__amenities", 
        "hotel__tags", 
        "hotel__external_reviews",
        "room_types__room_type"
    ).distinct()


def get_hotel_options_by_hotel_ids(
    hotel_ids: List[int], 
    tour_package_stop_id: Optional[int] = None
) -> QuerySet[HotelOption]:
    """Get hotel options for given hotel IDs, optionally filtered by tour package stop ID."""
    queryset = HotelOption.objects.filter(
        hotel_id__in=hotel_ids
    ).select_related(
        "hotel", "hotel__city", "stop__package__agency", "stop"
    ).prefetch_related(
        "hotel__images", 
        "hotel__amenities", 
        "hotel__tags", 
        "hotel__external_reviews",
        "room_types__room_type"
    )
    
    # Filter by tour package stop ID if provided
    if tour_package_stop_id is not None:
        queryset = queryset.filter(stop_id=tour_package_stop_id)
    
    return queryset.distinct()


def get_hotel_options_by_ids(hotel_option_ids: List[int]) -> QuerySet[HotelOption]:
    """Get hotel options by their IDs (hotel option IDs, not hotel IDs)."""
    return HotelOption.objects.filter(
        id__in=hotel_option_ids
    ).select_related(
        "hotel", "hotel__city", "stop__package__agency", "stop"
    ).prefetch_related(
        "hotel__images", 
        "hotel__amenities", 
        "hotel__tags", 
        "hotel__external_reviews",
        "room_types__room_type"
    ).distinct()


def get_available_hotel_options_for_rooms(
    hotel_options: QuerySet[HotelOption],
    rooms: List[Dict]
) -> Tuple[List[int], Dict[int, List]]:
    """
    Filter hotel options that can accommodate the requested room arrangement.
    Returns (available_hotel_option_ids, room_types_by_hotel_option).
    """
    hotel_option_ids_list = list(hotel_options.values_list('id', flat=True))
    room_types_by_hotel_option = {}
    
    if hotel_option_ids_list:
        all_room_type_options = HotelOptionRoomType.objects.filter(
            hotel_option_id__in=hotel_option_ids_list
        ).select_related('room_type')
        
        for room_type_option in all_room_type_options:
            hotel_option_id = room_type_option.hotel_option_id
            if hotel_option_id not in room_types_by_hotel_option:
                room_types_by_hotel_option[hotel_option_id] = []
            if room_type_option.room_type:
                room_types_by_hotel_option[hotel_option_id].append(room_type_option.room_type)
    
    available_hotel_option_ids = []
    hotel_options_list = list(hotel_options)
    
    for hotel_option in hotel_options_list:
        if _can_accommodate_rooms(hotel_option.id, room_types_by_hotel_option, rooms):
            available_hotel_option_ids.append(hotel_option.id)
    
    return available_hotel_option_ids, room_types_by_hotel_option


def _can_accommodate_rooms(
    hotel_option_id: int,
    room_types_by_hotel_option: Dict[int, List],
    rooms: List[Dict]
) -> bool:
    """Check if a hotel option can accommodate all requested rooms."""
    available_room_types = room_types_by_hotel_option.get(hotel_option_id, [])
    
    if not available_room_types:
        return False
    
    for room in rooms:
        room_adults = room["adults"]
        room_children = room.get("children", [])
        children_with_bed = [c for c in room_children if c.get("age", 0) >= 2]
        infants = [c for c in room_children if c.get("age", 0) < 2]
        
        room_matches = False
        for room_type in available_room_types:
            max_adults = room_type.max_adults or 0
            # Use sum of max_children_with_bed and max_children_without_bed for total children capacity
            # Fallback to max_children if new fields are not set (backward compatibility)
            max_children = (
                (room_type.max_children_with_bed + room_type.max_children_without_bed)
                if hasattr(room_type, 'max_children_with_bed') and hasattr(room_type, 'max_children_without_bed')
                else (room_type.max_children or 0)
            )
            max_infants = room_type.max_infants or 0
            
            if (room_adults <= max_adults and 
                len(children_with_bed) <= max_children and
                len(infants) <= max_infants):
                room_matches = True
                break
        
        if not room_matches:
            return False
    
    return True


def get_hotels_by_ids(hotel_ids: List[int]) -> QuerySet[Hotel]:
    """Get hotels by IDs with related data."""
    return Hotel.objects.filter(id__in=hotel_ids).select_related(
        "city"
    ).prefetch_related(
        "images", "amenities", "tags", "external_reviews"
    ) if hotel_ids else Hotel.objects.none()


def get_available_providers(
    packages: QuerySet[TourPackage],
    hotel_options: QuerySet[HotelOption]
) -> List[Dict[str, str]]:
    """Get available providers (agencies) from packages with available hotels."""
    available_providers_list = []
    seen_agency_ids = set()
    
    for pkg in packages:
        if pkg.agency and pkg.agency.id not in seen_agency_ids:
            pkg_hotel_options = hotel_options.filter(stop__package_id=pkg.id)
            if pkg_hotel_options.exists():
                seen_agency_ids.add(pkg.agency.id)
                agency = pkg.agency
                agency_key = getattr(agency, 'slug', None) or slugify(agency.name)
                available_providers_list.append({
                    "key": agency_key,
                    "value": agency.name
                })
    
    return sorted(available_providers_list, key=lambda x: x["value"])


def get_available_agency_services(
    available_package_ids: Set[int]
) -> List[Dict[str, str]]:
    """Get available agency services from tour packages."""
    package_agency_services = TourPackageAgencyService.objects.filter(
        tour_package_id__in=available_package_ids,
        show_in_hotel_search_api=True
    ).select_related('agency_service').distinct()
    
    available_services_list = []
    seen_service_ids = set()
    
    for pas in package_agency_services:
        if pas.agency_service and pas.agency_service.id not in seen_service_ids:
            seen_service_ids.add(pas.agency_service.id)
            service = pas.agency_service
            service_slug = _get_or_create_service_slug(service)
            
            available_services_list.append({
                "key": service_slug,
                "value": service.name
            })
    
    return sorted(available_services_list, key=lambda x: x["value"])


def _get_or_create_service_slug(service: AgencyService) -> str:
    """Get or create slug for agency service."""
    service_slug = getattr(service, 'slug', None)
    if not service_slug:
        service_slug = slugify(service.name)
        base_slug = service_slug
        idx = 1
        while AgencyService.objects.filter(slug=service_slug).exclude(pk=service.pk).exists():
            service_slug = f"{base_slug}-{idx}"
            idx += 1
        service.slug = service_slug
        service.save(update_fields=['slug'])
    return service_slug


def get_available_durations(
    packages: QuerySet[TourPackage],
    hotel_options: QuerySet[HotelOption]
) -> List[Dict[str, str]]:
    """Get available durations from packages with available hotels."""
    available_durations_set = set()
    
    for pkg in packages:
        if pkg.total_nights:
            pkg_hotel_options = hotel_options.filter(stop__package_id=pkg.id)
            if pkg_hotel_options.exists():
                available_durations_set.add(pkg.total_nights)
    
    available_durations = sorted(available_durations_set)
    return [
        {"key": str(duration), "value": f"{duration} شب"}
        for duration in available_durations
    ]


def get_price_range(hotel_option_ids: List[int]) -> Dict[str, int]:
    """Get min/max price range from hotel options."""
    prices = HotelOptionRoomType.objects.filter(
        hotel_option_id__in=hotel_option_ids
    ).values_list("base_price_irr", flat=True)
    
    if prices:
        return {"min": min(prices), "max": max(prices)}
    return {}


def get_available_meal_plans(hotel_options: QuerySet[HotelOption]) -> Set[str]:
    """Get unique meal plans from hotel options."""
    meal_plans = set()
    for hotel_option in hotel_options:
        if hotel_option.meal_service:
            meal_plans.add(hotel_option.meal_service)
    return meal_plans


def filter_hotel_options_by_rating(
    hotel_options: QuerySet[HotelOption],
    min_rating: int
) -> QuerySet[HotelOption]:
    """Filter hotel options by minimum star rating."""
    if min_rating > 0:
        return hotel_options.filter(hotel__stars__gte=min_rating)
    return hotel_options


def filter_hotel_options_by_agency_services(
    hotel_options: QuerySet[HotelOption],
    service_keys: List[str]
) -> QuerySet[HotelOption]:
    """Filter hotel options by agency services (UNION logic)."""
    if not service_keys:
        return hotel_options
    
    amenity_filters = Q()
    for service_key in service_keys:
        if service_key:
            matching_services = _find_matching_agency_services(service_key)
            if matching_services.exists():
                service_ids = list(matching_services.values_list('id', flat=True))
                amenity_filters |= Q(
                    stop__package__package_agency_services__agency_service_id__in=service_ids,
                    stop__package__package_agency_services__show_in_hotel_search_api=True
                )
    
    if amenity_filters:
        return hotel_options.filter(amenity_filters).distinct()
    return hotel_options


def _find_matching_agency_services(service_key: str) -> QuerySet[AgencyService]:
    """Find agency services matching the given key."""
    matching_services = AgencyService.objects.none()
    
    if hasattr(AgencyService, 'slug'):
        matching_services = AgencyService.objects.filter(slug=service_key)
        if not matching_services.exists():
            matching_services = AgencyService.objects.filter(slug=slugify(service_key))
    
    if not matching_services.exists():
        service_name_from_key = service_key.replace('_', ' ').replace('-', ' ')
        matching_services = AgencyService.objects.filter(name__iexact=service_name_from_key)
        if not matching_services.exists():
            matching_services = AgencyService.objects.filter(name__icontains=service_name_from_key)
    
    return matching_services


def filter_hotel_options_by_providers(
    hotel_options: QuerySet[HotelOption],
    provider_keys: List[str]
) -> QuerySet[HotelOption]:
    """Filter hotel options by providers (UNION logic)."""
    if not provider_keys:
        return hotel_options
    
    provider_filters = Q()
    for provider_key in provider_keys:
        if provider_key:
            matching_agencies = _find_matching_agencies(provider_key)
            if matching_agencies.exists():
                agency_ids = list(matching_agencies.values_list('id', flat=True))
                provider_filters |= Q(stop__package__agency_id__in=agency_ids)
    
    if provider_filters:
        return hotel_options.filter(provider_filters).distinct()
    return hotel_options


def _find_matching_agencies(provider_key: str) -> QuerySet[Agency]:
    """Find agencies matching the given key."""
    if hasattr(Agency, 'slug'):
        matching_agencies = Agency.objects.filter(slug=provider_key)
        if not matching_agencies.exists():
            matching_agencies = Agency.objects.filter(slug=slugify(provider_key))
    else:
        matching_agencies = Agency.objects.none()
    
    if not matching_agencies.exists():
        matching_agencies = Agency.objects.filter(name__iexact=provider_key)
        if not matching_agencies.exists():
            matching_agencies = Agency.objects.filter(name__icontains=provider_key)
    
    return matching_agencies


def filter_hotel_options_by_durations(
    hotel_options: QuerySet[HotelOption],
    duration_keys: List[str]
) -> QuerySet[HotelOption]:
    """Filter hotel options by durations (UNION logic)."""
    if not duration_keys:
        return hotel_options
    
    duration_values = []
    for duration_key in duration_keys:
        try:
            duration_values.append(int(duration_key))
        except (ValueError, TypeError):
            continue
    
    if duration_values:
        return hotel_options.filter(
            stop__package__total_nights__in=duration_values
        ).distinct()
    return hotel_options


def filter_hotel_options_by_meal_plans(
    hotel_options: QuerySet[HotelOption],
    meal_plan_keys: List[str]
) -> QuerySet[HotelOption]:
    """Filter hotel options by meal plans (UNION logic)."""
    if not meal_plan_keys:
        return hotel_options
    
    return hotel_options.filter(meal_service__in=meal_plan_keys).distinct()


def get_hotel_option_room_types(
    hotel_ids: List[int]
) -> QuerySet[HotelOptionRoomType]:
    """Get hotel option room types with related data."""
    return HotelOptionRoomType.objects.filter(
        hotel_option_id__in=hotel_ids
    ).select_related('hotel_option', 'room_type')


def get_package_by_id(package_id: int) -> TourPackage:
    """Get tour package by ID with related data."""
    return TourPackage.objects.select_related('agency').prefetch_related(
        'agency_services'
    ).get(id=package_id)


def get_departure_by_id(departure_id: int, package: TourPackage) -> Departure:
    """Get departure by ID for a specific package."""
    return Departure.objects.get(
        id=departure_id, 
        flight_option__package=package
    )


def get_hotel_option_room_type_by_id(hotel_option_id: int) -> HotelOptionRoomType:
    """Get hotel option room type by ID with related data."""
    return HotelOptionRoomType.objects.select_related(
        'hotel_option', 'hotel_option__hotel', 'hotel_option__hotel__city', 
        'hotel_option__stop', 'room_type'
    ).get(id=hotel_option_id)


def get_flight_options_by_package(package: TourPackage) -> QuerySet[FlightOption]:
    """Get all flight options for a package."""
    return FlightOption.objects.filter(
        package=package
    ).prefetch_related(
        'routes', 'routes__company', 'routes__origin', 'routes__destination'
    ).order_by('-created_at')