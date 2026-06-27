from django.db.models.signals import post_save, pre_delete
from django.dispatch import receiver
from django.db import transaction
from datetime import timedelta
from .models import ProviderHotelOffering
from accommodations.models import RoomAvailability
from accommodations.models import HotelRoomType


@receiver(post_save, sender=ProviderHotelOffering)
def create_room_availability_on_offering_save(sender, instance, created, **kwargs):
    """
    Signal to automatically create room availability records when a provider hotel offering is created or updated.
    This ensures that each room type selected by a provider has availability tracking for the specified time period.
    """
    if not instance.is_active:
        return
    
    # Get or create the HotelRoomType for this provider offering
    hotel_room_type, created_hrt = HotelRoomType.objects.get_or_create(
        hotel=instance.hotel,
        room_type=instance.room_type,
        defaults={'total_rooms': instance.available_rooms}
    )
    
    # Update total_rooms if the offering has more rooms than currently tracked
    if instance.available_rooms > hotel_room_type.total_rooms:
        hotel_room_type.total_rooms = instance.available_rooms
        hotel_room_type.save()
    
    # Create or update room availability for the offering period
    with transaction.atomic():
        # Check if availability already exists for this period
        existing_availability = RoomAvailability.objects.filter(
            hotel_room_type=hotel_room_type,
            start_date=instance.start_date,
            end_date=instance.end_date
        ).first()
        
        if existing_availability:
            # Update existing availability
            existing_availability.available_rooms = instance.available_rooms
            existing_availability.save()
        else:
            # Create new availability record
            RoomAvailability.objects.create(
                hotel_room_type=hotel_room_type,
                start_date=instance.start_date,
                end_date=instance.end_date,
                available_rooms=instance.available_rooms
            )


@receiver(pre_delete, sender=ProviderHotelOffering)
def cleanup_room_availability_on_offering_delete(sender, instance, **kwargs):
    """
    Signal to clean up room availability records when a provider hotel offering is deleted.
    This helps maintain data consistency.
    """
    try:
        # Get the HotelRoomType for this offering
        hotel_room_type = HotelRoomType.objects.get(
            hotel=instance.hotel,
            room_type=instance.room_type
        )
        
        # Remove availability records for this specific offering period
        RoomAvailability.objects.filter(
            hotel_room_type=hotel_room_type,
            start_date=instance.start_date,
            end_date=instance.end_date
        ).delete()
        
        # If no more offerings exist for this hotel-room-type combination,
        # we could optionally remove the HotelRoomType as well
        # But we'll keep it for now in case other providers use it
        
    except HotelRoomType.DoesNotExist:
        # HotelRoomType doesn't exist, nothing to clean up
        pass


@receiver(post_save, sender=ProviderHotelOffering)
def update_room_availability_on_offering_update(sender, instance, created, **kwargs):
    """
    Signal to update room availability when a provider hotel offering is updated.
    This ensures availability records stay in sync with provider offerings.
    """
    if created:
        return  # Already handled by create_room_availability_on_offering_save
    
    if not instance.is_active:
        # If offering is deactivated, remove its availability records
        try:
            hotel_room_type = HotelRoomType.objects.get(
                hotel=instance.hotel,
                room_type=instance.room_type
            )
            
            RoomAvailability.objects.filter(
                hotel_room_type=hotel_room_type,
                start_date=instance.start_date,
                end_date=instance.end_date
            ).delete()
            
        except HotelRoomType.DoesNotExist:
            pass
    else:
        # If offering is active, update/create availability records
        create_room_availability_on_offering_save(sender, instance, created, **kwargs)


def get_total_availability_time_for_room_type(hotel_room_type):
    """
    Helper function to calculate the total availability time for a specific room type.
    This can be used to show providers how much time their selected room types are available.
    """
    availabilities = RoomAvailability.objects.filter(
        hotel_room_type=hotel_room_type
    )
    
    total_days = 0
    for availability in availabilities:
        total_days += availability.duration_days
    
    return total_days


def get_provider_room_type_availability_summary(provider):
    """
    Helper function to get availability summary for all room types offered by a provider.
    This shows the total time each room type is available for the provider.
    """
    summary = []
    
    # Get all unique hotel-room-type combinations for this provider
    offerings = ProviderHotelOffering.objects.filter(
        provider=provider,
        is_active=True
    ).select_related('hotel', 'room_type')
    
    # Group by hotel-room-type combination
    room_type_combinations = {}
    for offering in offerings:
        key = (offering.hotel.id, offering.room_type.id)
        if key not in room_type_combinations:
            room_type_combinations[key] = {
                'hotel': offering.hotel,
                'room_type': offering.room_type,
                'offerings': []
            }
        room_type_combinations[key]['offerings'].append(offering)
    
    # Calculate availability for each combination
    for key, data in room_type_combinations.items():
        try:
            hotel_room_type = HotelRoomType.objects.get(
                hotel=data['hotel'],
                room_type=data['room_type']
            )
            
            total_availability_days = get_total_availability_time_for_room_type(hotel_room_type)
            
            summary.append({
                'hotel': data['hotel'],
                'room_type': data['room_type'],
                'total_availability_days': total_availability_days,
                'offerings_count': len(data['offerings']),
                'offerings': data['offerings']
            })
            
        except HotelRoomType.DoesNotExist:
            # HotelRoomType doesn't exist yet, will be created when offering is saved
            summary.append({
                'hotel': data['hotel'],
                'room_type': data['room_type'],
                'total_availability_days': 0,
                'offerings_count': len(data['offerings']),
                'offerings': data['offerings']
            })
    
    return summary


