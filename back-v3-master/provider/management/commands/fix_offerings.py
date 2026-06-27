from django.core.management.base import BaseCommand
from provider.models import ProviderHotelOffering


class Command(BaseCommand):
    help = 'Fix common issues with provider offerings'

    def add_arguments(self, parser):
        parser.add_argument(
            '--set-active',
            action='store_true',
            help='Set all offerings to active',
        )
        parser.add_argument(
            '--set-rooms',
            type=int,
            help='Set available_rooms to this value for all offerings',
        )

    def handle(self, *args, **options):
        if not (options['set_active'] or options['set_rooms']):
            self.stdout.write(self.style.ERROR("Please specify --set-active and/or --set-rooms"))
            return
        
        offerings = ProviderHotelOffering.objects.all()
        
        if not offerings.exists():
            self.stdout.write(self.style.ERROR("No offerings found"))
            return
        
        updated = 0
        
        for offering in offerings:
            changed = False
            
            if options['set_active'] and not offering.is_active:
                offering.is_active = True
                changed = True
                self.stdout.write(f"Setting offering {offering.id} to active")
            
            if options['set_rooms'] is not None and offering.available_rooms != options['set_rooms']:
                offering.available_rooms = options['set_rooms']
                changed = True
                self.stdout.write(f"Setting offering {offering.id} available_rooms to {options['set_rooms']}")
            
            if changed:
                offering.save()
                updated += 1
        
        self.stdout.write(self.style.SUCCESS(f"\nUpdated {updated} offerings"))

