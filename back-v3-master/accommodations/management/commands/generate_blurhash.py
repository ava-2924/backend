from django.core.management.base import BaseCommand
from accommodations.models import HotelImage
from core.utils import generate_blurhash
from django.conf import settings
import os

class Command(BaseCommand):
    help = 'Generate blurhash for images that don\'t have one'

    def handle(self, *args, **options):
        updated_count = 0
        
        for image in HotelImage.objects.filter(blurhash__isnull=True):
            if image.image:
                try:
                    # Try to find the image file in different locations
                    image_path = None
                    
                    # First try the current path
                    if os.path.exists(image.image.path):
                        image_path = image.image.path
                    else:
                        # Try the media directory
                        media_path = os.path.join(settings.MEDIA_ROOT, str(image.image))
                        if os.path.exists(media_path):
                            image_path = media_path
                        else:
                            # Try the old hotelimages directory
                            old_path = os.path.join('hotelimages', str(image.image).replace('hotelimages/', ''))
                            if os.path.exists(old_path):
                                image_path = old_path
                    
                    if image_path:
                        self.stdout.write(f'Found image file for image {image.id} at: {image_path}')
                        # Generate blurhash for the image
                        blurhash_value = generate_blurhash(image_path)
                        if blurhash_value:
                            image.blurhash = blurhash_value
                            image.save()
                            updated_count += 1
                            self.stdout.write(f'Generated blurhash for image {image.id}: {blurhash_value[:10]}...')
                        else:
                            self.stdout.write(f'Could not generate blurhash for image {image.id}')
                    else:
                        self.stdout.write(f'Could not find image file for image {image.id}')
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'Error generating blurhash for image {image.id}: {e}')
                    )
            else:
                self.stdout.write(f'Image {image.id} has no image file')
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully generated blurhash for {updated_count} images')
        )
