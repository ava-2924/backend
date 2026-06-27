from django.core.management.base import BaseCommand
from accommodations.models import Hotel, HotelRoomType
from provider.models import ProviderHotelOffering, Provider
from locations.models import City


class Command(BaseCommand):
    help = 'Check what hotel data exists and why search might be failing'

    def handle(self, *args, **options):
        self.stdout.write("=== Hotel Data Check ===\n")
        
        # 1. Check cities
        self.stdout.write("1. Cities:")
        cities = City.objects.all()[:10]
        for city in cities:
            self.stdout.write(f"   - {city.name} (ID: {city.id})")
        self.stdout.write(f"   Total cities: {City.objects.count()}\n")
        
        # 2. Check hotels
        self.stdout.write("2. Hotels:")
        hotels = Hotel.objects.all()[:10]
        for hotel in hotels:
            self.stdout.write(f"   - {hotel.name} (City: {hotel.city.name}, ID: {hotel.id})")
        self.stdout.write(f"   Total hotels: {Hotel.objects.count()}\n")
        
        # 3. Check providers
        self.stdout.write("3. Providers:")
        providers = Provider.objects.all()[:10]
        for provider in providers:
            self.stdout.write(f"   - {provider.name} (ID: {provider.id}, Active: {provider.is_active})")
        self.stdout.write(f"   Total providers: {Provider.objects.count()}\n")
        
        # 4. Check hotel room types
        self.stdout.write("4. Hotel Room Types:")
        room_types = HotelRoomType.objects.all()[:10]
        for rt in room_types:
            self.stdout.write(f"   - {rt.hotel.name} → {rt.room_type.name} ({rt.total_rooms} rooms)")
        self.stdout.write(f"   Total room types: {HotelRoomType.objects.count()}\n")
        
        # 5. Check provider offerings
        self.stdout.write("5. Provider Hotel Offerings:")
        offerings = ProviderHotelOffering.objects.all()
        self.stdout.write(f"   Total offerings: {offerings.count()}")
        
        if offerings.exists():
            active = offerings.filter(is_active=True)
            self.stdout.write(f"   Active offerings: {active.count()}")
            
            with_rooms = active.filter(available_rooms__gt=0)
            self.stdout.write(f"   Active with available rooms: {with_rooms.count()}")
            
            if with_rooms.exists():
                self.stdout.write("\n   Sample active offerings:")
                for offering in with_rooms[:5]:
                    self.stdout.write(f"   - ID: {offering.id}")
                    self.stdout.write(f"     Provider: {offering.provider.name}")
                    self.stdout.write(f"     Hotel: {offering.hotel.name} ({offering.hotel.city.name})")
                    self.stdout.write(f"     Room Type: {offering.room_type.name}")
                    self.stdout.write(f"     Dates: {offering.start_date} to {offering.end_date}")
                    self.stdout.write(f"     Available Rooms: {offering.available_rooms}")
                    
                    # Check if dates look suspicious
                    if offering.start_date.year < 2020 or offering.end_date.year < 2020:
                        self.stdout.write(self.style.ERROR("     ⚠️  Dates appear to be in Jalali format!"))
                    elif offering.start_date.year > 2100:
                        self.stdout.write(self.style.ERROR("     ⚠️  Dates look suspicious!"))
            else:
                self.stdout.write(self.style.ERROR("\n   ❌ No active offerings with available rooms!"))
                self.stdout.write("\n   Checking why...")
                
                inactive = offerings.filter(is_active=False)
                zero_rooms = offerings.filter(available_rooms=0)
                
                self.stdout.write(f"   - Inactive: {inactive.count()}")
                self.stdout.write(f"   - Zero rooms: {zero_rooms.count()}")
                
                if offerings.exists():
                    sample = offerings.first()
                    self.stdout.write(f"\n   Sample offering:")
                    self.stdout.write(f"   - Active: {sample.is_active}")
                    self.stdout.write(f"   - Available Rooms: {sample.available_rooms}")
                    self.stdout.write(f"   - Dates: {sample.start_date} to {sample.end_date}")
        else:
            self.stdout.write(self.style.ERROR("   ❌ NO OFFERINGS FOUND AT ALL!"))
            self.stdout.write("\n   This is why the API returns empty results.")
            self.stdout.write("   You need to create ProviderHotelOffering records in Django admin.")
        
        # 6. Summary and recommendations
        self.stdout.write(f"\n{'='*60}")
        if offerings.exists() and with_rooms.exists():
            self.stdout.write(self.style.SUCCESS("✓ Data looks good. Check the destination name matches."))
        else:
            self.stdout.write(self.style.ERROR("❌ ISSUE FOUND: Missing or inactive provider offerings"))
            self.stdout.write("\nTO FIX:")
            self.stdout.write("1. Go to: https://v2.tourbin.ai/admin/provider/providerhoteloffering/add/")
            self.stdout.write("2. Create offerings with:")
            self.stdout.write("   - Select a Provider")
            self.stdout.write("   - Select a Hotel (from مشهد)")
            self.stdout.write("   - Select a Room Type")
            self.stdout.write("   - Start Date: 2025-01-01 (Gregorian, not Jalali!)")
            self.stdout.write("   - End Date: 2025-12-31 (Gregorian, not Jalali!)")
            self.stdout.write("   - Available Rooms: 10 (or any number > 0)")
            self.stdout.write("   - Price per Night: 100000")
            self.stdout.write("   - Is Active: ✓ CHECK THIS BOX")
            self.stdout.write("3. Save the offering")

