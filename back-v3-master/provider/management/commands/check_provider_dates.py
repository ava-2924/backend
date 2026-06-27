from django.core.management.base import BaseCommand
from provider.models import ProviderHotelOffering
from datetime import date


class Command(BaseCommand):
    help = 'Check if ProviderHotelOffering dates are in Gregorian format'

    def handle(self, *args, **options):
        self.stdout.write("Checking ProviderHotelOffering dates...")
        
        sample_offerings = ProviderHotelOffering.objects.all()[:5]
        
        if not sample_offerings.exists():
            self.stdout.write(self.style.WARNING("No provider offerings found in database"))
            return
        
        self.stdout.write(f"\nFound {ProviderHotelOffering.objects.count()} total offerings")
        self.stdout.write("\nSample offerings:")
        
        issues_found = False
        for offering in sample_offerings:
            self.stdout.write(f"\nID: {offering.id}")
            self.stdout.write(f"  Hotel: {offering.hotel.name}")
            self.stdout.write(f"  Start Date: {offering.start_date} (Year: {offering.start_date.year})")
            self.stdout.write(f"  End Date: {offering.end_date} (Year: {offering.end_date.year})")
            
            # Check if dates are in Jalali (year starts with 14XX) or far future/past
            if offering.start_date.year < 2020 or offering.start_date.year > 2100:
                self.stdout.write(self.style.ERROR("  ⚠️  ISSUE: Date appears to be in Jalali format!"))
                issues_found = True
        
        if issues_found:
            self.stdout.write(self.style.ERROR("\n⚠️  ISSUE DETECTED: Some dates are likely in Jalali format!"))
            self.stdout.write(self.style.WARNING("\nTo fix this, you need to convert Jalali dates to Gregorian."))
            self.stdout.write("Run: python manage.py convert_provider_dates_to_gregorian")
        else:
            self.stdout.write(self.style.SUCCESS("\n✓ All dates appear to be in Gregorian format"))

