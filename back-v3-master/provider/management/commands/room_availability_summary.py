from django.core.management.base import BaseCommand, CommandError
from provider.models import Provider
from provider.signals import get_provider_room_type_availability_summary
from datetime import datetime


class Command(BaseCommand):
    help = 'Show room type availability summary for providers'

    def add_arguments(self, parser):
        parser.add_argument(
            '--provider-id',
            type=int,
            help='Show summary for a specific provider ID',
        )
        parser.add_argument(
            '--all',
            action='store_true',
            help='Show summary for all providers',
        )
        parser.add_argument(
            '--format',
            choices=['table', 'detailed', 'json'],
            default='table',
            help='Output format (default: table)',
        )

    def handle(self, *args, **options):
        provider_id = options.get('provider_id')
        show_all = options.get('all', False)
        output_format = options.get('format', 'table')

        if provider_id:
            try:
                providers = [Provider.objects.get(id=provider_id)]
            except Provider.DoesNotExist:
                raise CommandError(f'Provider with ID {provider_id} does not exist')
        elif show_all:
            providers = Provider.objects.all().order_by('name')
        else:
            raise CommandError('Please specify --provider-id or --all')

        if not providers:
            self.stdout.write(self.style.WARNING('No providers found'))
            return

        for provider in providers:
            self.show_provider_summary(provider, output_format)

    def show_provider_summary(self, provider, output_format):
        """Show availability summary for a specific provider"""
        summary = get_provider_room_type_availability_summary(provider)
        
        if output_format == 'json':
            self.show_json_format(provider, summary)
        elif output_format == 'detailed':
            self.show_detailed_format(provider, summary)
        else:
            self.show_table_format(provider, summary)

    def show_table_format(self, provider, summary):
        """Show summary in table format"""
        self.stdout.write(f"\n{'='*80}")
        self.stdout.write(f"ROOM TYPE AVAILABILITY SUMMARY - {provider.name.upper()}")
        self.stdout.write(f"{'='*80}")
        
        if not summary:
            self.stdout.write(self.style.WARNING("  No room type offerings found for this provider"))
            return

        # Table header
        self.stdout.write(f"\n{'Hotel':<30} {'Room Type':<25} {'Total Days':<12} {'Offerings':<10}")
        self.stdout.write(f"{'-'*80}")
        
        total_days_all = 0
        for item in summary:
            hotel_name = item['hotel'].name[:28]
            room_type_name = item['room_type'].name[:23]
            total_days = item['total_availability_days']
            offerings_count = item['offerings_count']
            
            self.stdout.write(f"{hotel_name:<30} {room_type_name:<25} {total_days:<12} {offerings_count:<10}")
            total_days_all += total_days
        
        self.stdout.write(f"{'-'*80}")
        self.stdout.write(f"{'TOTAL AVAILABILITY DAYS':<55} {total_days_all:<12}")
        self.stdout.write(f"{'='*80}")

    def show_detailed_format(self, provider, summary):
        """Show detailed summary format"""
        self.stdout.write(f"\n{'='*100}")
        self.stdout.write(f"DETAILED ROOM TYPE AVAILABILITY - {provider.name.upper()}")
        self.stdout.write(f"{'='*100}")
        
        if not summary:
            self.stdout.write(self.style.WARNING("  No room type offerings found for this provider"))
            return

        for i, item in enumerate(summary, 1):
            self.stdout.write(f"\n{i}. {item['hotel'].name} - {item['room_type'].name}")
            self.stdout.write(f"   Total Availability: {item['total_availability_days']} days")
            self.stdout.write(f"   Number of Offerings: {item['offerings_count']}")
            
            if item['offerings']:
                self.stdout.write(f"   Offerings:")
                for offering in item['offerings']:
                    self.stdout.write(f"     - {offering.start_date} to {offering.end_date} "
                                    f"({offering.duration_days} days, {offering.available_rooms} rooms)")
            
            self.stdout.write(f"   {'-'*60}")

    def show_json_format(self, provider, summary):
        """Show summary in JSON format"""
        import json
        
        data = {
            'provider': {
                'id': provider.id,
                'name': provider.name,
                'stars': float(provider.stars),
                'is_active': provider.is_active
            },
            'room_type_availability': []
        }
        
        for item in summary:
            data['room_type_availability'].append({
                'hotel': {
                    'id': item['hotel'].id,
                    'name': item['hotel'].name,
                    'city': item['hotel'].city.name if item['hotel'].city else None
                },
                'room_type': {
                    'id': item['room_type'].id,
                    'name': item['room_type'].name,
                    'capacity': item['room_type'].capacity
                },
                'total_availability_days': item['total_availability_days'],
                'offerings_count': item['offerings_count'],
                'offerings': [
                    {
                        'id': offering.id,
                        'start_date': offering.start_date.isoformat(),
                        'end_date': offering.end_date.isoformat(),
                        'duration_days': offering.duration_days,
                        'available_rooms': offering.available_rooms,
                        'price_per_night': float(offering.price_per_night)
                    }
                    for offering in item['offerings']
                ]
            })
        
        self.stdout.write(json.dumps(data, indent=2))


