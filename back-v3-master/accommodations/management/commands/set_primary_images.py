from django.core.management.base import BaseCommand
from accommodations.models import Hotel, HotelImage

class Command(BaseCommand):
    help = 'Set primary images for hotels that don\'t have one'

    def handle(self, *args, **options):
        updated_count = 0
        
        for hotel in Hotel.objects.all():
            # Check if hotel already has a primary image
            if hotel.primary_image:
                self.stdout.write(f'Hotel "{hotel.name}" already has a primary image')
                continue
            
            # Get the first image for this hotel
            first_image = hotel.images.first()
            if first_image:
                # Set it as primary
                first_image.is_primary = True
                first_image.save()
                updated_count += 1
                self.stdout.write(f'Set primary image for hotel "{hotel.name}" (image ID: {first_image.id})')
            else:
                self.stdout.write(f'Hotel "{hotel.name}" has no images')
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully set primary images for {updated_count} hotels')
        )

