from django.core.management.base import BaseCommand
from accommodations.models import HotelImage
from django.conf import settings
import os

class Command(BaseCommand):
    help = 'Update image paths in database to point to media directory'

    def handle(self, *args, **options):
        updated_count = 0
        
        for image in HotelImage.objects.all():
            if image.image:
                current_path = str(image.image)
                # Check if the path needs updating
                if not current_path.startswith('hotelimages/'):
                    continue
                
                # Check if the file exists in the media directory
                media_path = os.path.join(settings.MEDIA_ROOT, current_path)
                if os.path.exists(media_path):
                    # The path is already correct, no need to update
                    continue
                
                # Try to find the file in the old location and update the path
                old_path = os.path.join('hotelimages', current_path.replace('hotelimages/', ''))
                if os.path.exists(old_path):
                    # Update the image field to point to the correct path
                    new_path = current_path.replace('hotelimages/', 'hotelimages/')
                    # The path should already be correct, but let's verify
                    if os.path.exists(os.path.join(settings.MEDIA_ROOT, new_path)):
                        self.stdout.write(f'Image {image.id} path is correct: {current_path}')
                        updated_count += 1
                    else:
                        self.stdout.write(
                            self.style.WARNING(f'Image {image.id} file not found: {current_path}')
                        )
                else:
                    self.stdout.write(
                        self.style.WARNING(f'Image {image.id} file not found in old location: {old_path}')
                    )
            else:
                self.stdout.write(f'Image {image.id} has no image file')
        
        self.stdout.write(
            self.style.SUCCESS(f'Processed {HotelImage.objects.count()} images, {updated_count} were correct')
        )

