from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = 'Run SQL queries to check provider offerings'

    def handle(self, *args, **options):
        with connection.cursor() as cursor:
            # Check all offerings
            cursor.execute("""
                SELECT 
                    pho.id,
                    p.name as provider_name,
                    h.name as hotel_name,
                    c.name as city_name,
                    rt.name as room_type_name,
                    pho.start_date,
                    pho.end_date,
                    pho.available_rooms,
                    pho.is_active,
                    pho.provider_id,
                    pho.hotel_id,
                    pho.room_type_id
                FROM provider_providerhoteloffering pho
                JOIN provider_provider p ON pho.provider_id = p.id
                JOIN accommodations_hotel h ON pho.hotel_id = h.id
                JOIN locations_city c ON h.city_id = c.id
                JOIN accommodations_roomtype rt ON pho.room_type_id = rt.id
                ORDER BY pho.id DESC
                LIMIT 20
            """)
            
            rows = cursor.fetchall()
            
            self.stdout.write("=== Provider Hotel Offerings ===\n")
            self.stdout.write(f"Found {len(rows)} offerings:\n")
            
            for row in rows:
                offering_id, provider, hotel, city, room_type, start_date, end_date, available_rooms, is_active, provider_id, hotel_id, room_type_id = row
                
                self.stdout.write(f"ID: {offering_id}")
                self.stdout.write(f"  Provider: {provider}")
                self.stdout.write(f"  Hotel: {hotel} ({city})")
                self.stdout.write(f"  Room Type: {room_type}")
                self.stdout.write(f"  Dates: {start_date} to {end_date}")
                self.stdout.write(f"  Available Rooms: {available_rooms}")
                self.stdout.write(f"  Is Active: {is_active}")
                
                # Check for issues
                issues = []
                if not is_active:
                    issues.append("NOT ACTIVE")
                if available_rooms == 0:
                    issues.append("ZERO ROOMS")
                if start_date.year < 2020 or end_date.year < 2020:
                    issues.append("JALALI DATES")
                if start_date.year > 2100:
                    issues.append("SUSPICIOUS DATES")
                
                if issues:
                    self.stdout.write(self.style.ERROR(f"  ⚠️  ISSUES: {', '.join(issues)}"))
                
                self.stdout.write("")
            
            # Summary counts
            cursor.execute("SELECT COUNT(*) FROM provider_providerhoteloffering")
            total = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM provider_providerhoteloffering WHERE is_active = true")
            active = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM provider_providerhoteloffering WHERE is_active = true AND available_rooms > 0")
            active_with_rooms = cursor.fetchone()[0]
            
            self.stdout.write(f"\n=== Summary ===")
            self.stdout.write(f"Total offerings: {total}")
            self.stdout.write(f"Active offerings: {active}")
            self.stdout.write(f"Active with available rooms: {active_with_rooms}")
            
            if active_with_rooms == 0:
                self.stdout.write(self.style.ERROR("\n❌ NO ACTIVE OFFERINGS WITH AVAILABLE ROOMS!"))
                self.stdout.write("\nTO FIX: Update your offerings in Django admin:")
                self.stdout.write("1. Set 'Is Active' to ✓")
                self.stdout.write("2. Set 'Available Rooms' to > 0")
                self.stdout.write("3. Ensure dates are in Gregorian format (2025-XX-XX)")

