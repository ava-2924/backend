from django.core.management.base import BaseCommand, CommandError
from django.db import transaction, models
from provider.models import HotelImage


class Command(BaseCommand):
    help = 'Optimize all hotel images by converting them to WebP and generating blurhash'

    def add_arguments(self, parser):
        parser.add_argument(
            '--hotel-id',
            type=int,
            help='Optimize images for a specific hotel ID only',
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Force re-optimization of already optimized images',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be optimized without making changes',
        )

    def handle(self, *args, **options):
        hotel_id = options.get('hotel_id')
        force = options.get('force', False)
        dry_run = options.get('dry_run', False)

        # Build queryset
        queryset = HotelImage.objects.all()
        if hotel_id:
            queryset = queryset.filter(hotel_id=hotel_id)
        
        if not force:
            queryset = queryset.filter(
                models.Q(optimized_image__isnull=True) | 
                models.Q(optimized_image='') |
                models.Q(blurhash__isnull=True) |
                models.Q(blurhash='')
            )

        total_images = queryset.count()
        
        if total_images == 0:
            self.stdout.write(
                self.style.WARNING('No images found to optimize.')
            )
            return

        self.stdout.write(
            f"Found {total_images} images to optimize..."
        )

        if dry_run:
            self.stdout.write(
                self.style.WARNING('DRY RUN - No changes will be made')
            )
            for image_obj in queryset:
                self.stdout.write(f"Would optimize: {image_obj.hotel.name} - {image_obj.caption or 'Image'}")
            return

        optimized_count = 0
        error_count = 0

        with transaction.atomic():
            for image_obj in queryset:
                try:
                    if image_obj.image:
                        self.stdout.write(f"Optimizing: {image_obj.hotel.name} - {image_obj.caption or 'Image'}")
                        
                        # Optimize the image
                        image_obj.optimize_image()
                        image_obj.save(update_fields=['optimized_image', 'blurhash', 'image_size', 'optimized_size'])
                        
                        optimized_count += 1
                        
                        # Show compression info
                        if image_obj.compression_ratio:
                            self.stdout.write(
                                f"  ✓ Optimized: {image_obj.compression_ratio}% smaller "
                                f"({image_obj.size_saved_bytes} bytes saved)"
                            )
                        else:
                            self.stdout.write("  ✓ Optimized (no compression data)")
                    
                except Exception as e:
                    error_count += 1
                    self.stdout.write(
                        self.style.ERROR(f"  ✗ Error optimizing {image_obj.id}: {str(e)}")
                    )

        # Summary
        self.stdout.write(
            self.style.SUCCESS(
                f"\nOptimization complete!\n"
                f"✓ Successfully optimized: {optimized_count} images\n"
                f"✗ Errors: {error_count} images\n"
                f"📊 Total processed: {optimized_count + error_count} images"
            )
        )

        if optimized_count > 0:
            # Calculate total savings
            total_saved = sum(
                img.size_saved_bytes for img in queryset.filter(optimized_image__isnull=False)
                if img.size_saved_bytes
            )
            if total_saved:
                self.stdout.write(
                    self.style.SUCCESS(
                        f"💾 Total bytes saved: {total_saved:,} bytes ({total_saved / 1024 / 1024:.2f} MB)"
                    )
                )
