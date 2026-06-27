from django.core.management.base import BaseCommand
import os
import shutil
from django.conf import settings
from pathlib import Path

class Command(BaseCommand):
    help = 'Move existing hotel images from hotelimages/ to media/hotelimages/'

    def handle(self, *args, **options):
        # Source and destination directories
        source_dir = Path('hotelimages')
        dest_dir = Path(settings.MEDIA_ROOT) / 'hotelimages'
        
        if not source_dir.exists():
            self.stdout.write(
                self.style.WARNING('Source directory hotelimages/ does not exist')
            )
            return
        
        # Create destination directory if it doesn't exist
        dest_dir.mkdir(parents=True, exist_ok=True)
        
        # Move all files and directories
        moved_count = 0
        for item in source_dir.iterdir():
            dest_path = dest_dir / item.name
            if item.is_file():
                shutil.copy2(item, dest_path)
                moved_count += 1
                self.stdout.write(f'Moved file: {item.name}')
            elif item.is_dir():
                if dest_path.exists():
                    shutil.rmtree(dest_path)
                shutil.copytree(item, dest_path)
                moved_count += 1
                self.stdout.write(f'Moved directory: {item.name}')
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully moved {moved_count} items to {dest_dir}')
        )

