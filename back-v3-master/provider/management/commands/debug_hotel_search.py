from django.core.management.base import BaseCommand
from accommodations.models import Hotel, HotelRoomType
from provider.models import ProviderHotelOffering
from locations.models import City


class Command(BaseCommand):
    help = 'Debug hotel search to find why no results are returned'

    def add_arguments(self, parser):
        parser.add_argument('destination', type=str, help='Destination city name')

    def handle(self, *args, **options):
        destination = options['destination']
        
        self.stdout.write(f"=== Debugging Hotel Search for: {destination} ===\n")
        
        # 1. Check if city exists
        self.stdout.write("1. Checking cities...")
        cities = City.objects.filter(name__icontains=destination)
        self.stdout.write(f"   Found {cities.count()} matching cities:")
        for city in cities:
            self.stdout.write(f"   - {city.name} (ID: {city.id})")
        
        if not cities.exists():
            self.stdout.write(self.style.ERROR("   ❌ No cities found! This is the problem."))
            return
        
        # 2. Check hotels in those cities
        self.stdout.write(f"\n2. Checking hotels in these cities...")
        hotels = Hotel.objects.filter(city__name__icontains=destination)
        self.stdout.write(f"   Found {hotels.count()} hotels:")
        for hotel in hotels[:5]:
            self.stdout.write(f"   - {hotel.name} (ID: {hotel.id}, City: {hotel.city.name})")
        
        if not hotels.exists():
            self.stdout.write(self.style.ERROR("   ❌ No hotels found! This is the problem."))
            return
        
        # 3. Check room types
        self.stdout.write(f"\n3. Checking room types...")
        total_room_types = HotelRoomType.objects.filter(hotel__city__name__icontains=destination).count()
        self.stdout.write(f"   Found {total_room_types} room types")
        
        if total_room_types == 0:
            self.stdout.write(self.style.ERROR("   ❌ No room types found! This is the problem."))
            self.stdout.write("   Hotels exist but have no room types configured.")
            return
        
        # 4. Check provider offerings
        self.stdout.write(f"\n4. Checking provider offerings...")
        offerings = ProviderHotelOffering.objects.filter(hotel__city__name__icontains=destination)
        self.stdout.write(f"   Found {offerings.count()} total offerings")
        
        active_offerings = offerings.filter(is_active=True, available_rooms__gt=0)
        self.stdout.write(f"   Found {active_offerings.count()} active offerings with available rooms")
        
        if active_offerings.exists():
            self.stdout.write(f"\n   Sample active offerings:")
            for offering in active_offerings[:3]:
                self.stdout.write(f"   - ID: {offering.id}")
                self.stdout.write(f"     Hotel: {offering.hotel.name}")
                self.stdout.write(f"     Room Type: {offering.room_type.name}")
                self.stdout.write(f"     Dates: {offering.start_date} to {offering.end_date}")
                self.stdout.write(f"     Available Rooms: {offering.available_rooms}")
                self.stdout.write(f"     Is Active: {offering.is_active}")
                
                # Check if dates are suspicious
                if offering.start_date.year < 2020 or offering.end_date.year < 2020:
                    self.stdout.write(self.style.ERROR(f"     ⚠️  WARNING: Dates appear to be in Jalali format!"))
        else:
            self.stdout.write(self.style.ERROR("   ❌ No active offerings found! This is likely the problem."))
            self.stdout.write("\n   Checking if dates might be the issue...")
            
            inactive_offerings = offerings.filter(is_active=False)
            zero_rooms = offerings.filter(available_rooms=0)
            
            self.stdout.write(f"   - Inactive offerings: {inactive_offerings.count()}")
            self.stdout.write(f"   - Offerings with 0 rooms: {zero_rooms.count()}")
            
            if offerings.exists():
                sample = offerings.first()
                self.stdout.write(f"\n   Sample offering:")
                self.stdout.write(f"   - Dates: {sample.start_date} to {sample.end_date}")
                self.stdout.write(f"   - Available Rooms: {sample.available_rooms}")
                self.stdout.write(f"   - Is Active: {sample.is_active}")
        
        # 5. Summary
        self.stdout.write(f"\n{'='*60}")
        self.stdout.write("SUMMARY:")
        self.stdout.write(f"  - Cities: {'✓' if cities.exists() else '✗'}")
        self.stdout.write(f"  - Hotels: {'✓' if hotels.exists() else '✗'}")
        self.stdout.write(f"  - Room Types: {'✓' if total_room_types > 0 else '✗'}")
        self.stdout.write(f"  - Active Offerings: {'✓' if active_offerings.exists() else '✗'}")
        
        if not active_offerings.exists():
            self.stdout.write(self.style.ERROR("\n❌ ISSUE: No active provider offerings found!"))
            self.stdout.write("\nTo fix:")
            self.stdout.write("1. Go to Django admin: /admin/provider/providerhoteloffering/add/")
            self.stdout.write("2. Create offerings with:")
            self.stdout.write("   - Is Active: ✓ checked")
            self.stdout.write("   - Available Rooms: > 0")
            self.stdout.write("   - Dates in Gregorian format (e.g., 2025-01-01)")
        else:
            self.stdout.write(self.style.SUCCESS("\n✓ All checks passed. Check date ranges in offerings."))

