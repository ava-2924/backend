from django.core.management.base import BaseCommand
from provider.models import ProviderHotelOffering
from datetime import date
from jalali_date import datetime2jalali, jalali2datetime


class Command(BaseCommand):
    help = 'Convert ProviderHotelOffering dates from Jalali to Gregorian format'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be changed without actually changing the database',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        
        if dry_run:
            self.stdout.write(self.style.WARNING("DRY RUN MODE - No changes will be made"))
        
        offerings = ProviderHotelOffering.objects.all()
        
        if not offerings.exists():
            self.stdout.write(self.style.WARNING("No provider offerings found"))
            return
        
        self.stdout.write(f"Found {offerings.count()} offerings to check")
        
        converted_count = 0
        skipped_count = 0
        
        for offering in offerings:
            original_start = offering.start_date
            original_end = offering.end_date
            
            # Check if dates need conversion (year < 2020 indicates Jalali)
            needs_conversion = offering.start_date.year < 2020 or offering.end_date.year < 2020
            
            if not needs_conversion:
                skipped_count += 1
                continue
            
            self.stdout.write(f"\nOffering ID {offering.id}:")
            self.stdout.write(f"  Hotel: {offering.hotel.name}")
            self.stdout.write(f"  Original dates: {original_start} to {original_end}")
            
            # Convert from Jalali to Gregorian
            # Assume the dates are stored as Jalali date strings
            try:
                # Parse Jalali date: if it's stored as string like "1404-10-05"
                if isinstance(original_start, str):
                    jalali_year, jalali_month, jalali_day = map(int, original_start.split('-'))
                else:
                    # If it's a date object with incorrect year
                    jalali_year = original_start.year
                    jalali_month = original_start.month
                    jalali_day = original_start.day
                
                # Convert Jalali to Gregorian
                gregorian_start = jalali2datetime(jalali_year, jalali_month, jalali_day).date()
                
                # Same for end date
                if isinstance(original_end, str):
                    jalali_year, jalali_month, jalali_day = map(int, original_end.split('-'))
                else:
                    jalali_year = original_end.year
                    jalali_month = original_end.month
                    jalali_day = original_end.day
                
                gregorian_end = jalali2datetime(jalali_year, jalali_month, jalali_day).date()
                
                self.stdout.write(f"  Converted dates: {gregorian_start} to {gregorian_end}")
                
                if not dry_run:
                    offering.start_date = gregorian_start
                    offering.end_date = gregorian_end
                    offering.save()
                    converted_count += 1
                    self.stdout.write(self.style.SUCCESS("  ✓ Converted and saved"))
                else:
                    self.stdout.write(self.style.WARNING("  (Would convert and save)"))
                    converted_count += 1
                    
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"  ✗ Error converting: {e}"))
        
        self.stdout.write(f"\n{'='*50}")
        if dry_run:
            self.stdout.write(self.style.WARNING(f"Would convert: {converted_count} offerings"))
        else:
            self.stdout.write(self.style.SUCCESS(f"Converted: {converted_count} offerings"))
        self.stdout.write(f"Skipped (already Gregorian): {skipped_count} offerings")

