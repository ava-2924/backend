# Generated migration to populate AgencyService slugs

from django.db import migrations
from django.utils.text import slugify


def populate_agencyservice_slugs(apps, schema_editor):
    """
    Populate slugs for all existing AgencyService records.
    """
    AgencyService = apps.get_model('tour', 'AgencyService')
    
    for service in AgencyService.objects.all():
        if not service.slug:
            base_slug = slugify(service.name)
            slug = base_slug
            idx = 1
            # Ensure uniqueness
            while AgencyService.objects.filter(slug=slug).exclude(pk=service.pk).exists():
                slug = f"{base_slug}-{idx}"
                idx += 1
            service.slug = slug
            service.save(update_fields=['slug'])


def reverse_populate_agencyservice_slugs(apps, schema_editor):
    """
    Reverse migration - clear slugs (optional, can be left empty)
    """
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('tour', '0017_agencyservice_slug'),
    ]

    operations = [
        migrations.RunPython(
            populate_agencyservice_slugs,
            reverse_populate_agencyservice_slugs
        ),
    ]

