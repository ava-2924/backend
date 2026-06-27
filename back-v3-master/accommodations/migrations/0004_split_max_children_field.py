# Generated manually to split max_children into max_children_with_bed and max_children_without_bed

from django.db import migrations, models


def migrate_max_children_data(apps, schema_editor):
    """Migrate existing max_children data to the new fields"""
    RoomType = apps.get_model('accommodations', 'RoomType')
    
    # For each existing RoomType, copy max_children to max_children_with_bed
    # and set max_children_without_bed to 0 as default
    for room_type in RoomType.objects.all():
        if room_type.max_children is not None:
            room_type.max_children_with_bed = room_type.max_children
            room_type.max_children_without_bed = 0
            room_type.save()


def reverse_migration(apps, schema_editor):
    """Reverse migration - copy data back to max_children"""
    RoomType = apps.get_model('accommodations', 'RoomType')
    
    # Copy max_children_with_bed back to max_children
    for room_type in RoomType.objects.all():
        room_type.max_children = room_type.max_children_with_bed
        room_type.save()


class Migration(migrations.Migration):

    dependencies = [
        ('accommodations', '0003_remove_roomtype_default_arrangement_fields'),
    ]

    operations = [
        # Add new fields
        migrations.AddField(
            model_name='roomtype',
            name='max_children_with_bed',
            field=models.PositiveIntegerField(default=0, help_text='Maximum number of children (age >= 2) with bed'),
        ),
        migrations.AddField(
            model_name='roomtype',
            name='max_children_without_bed',
            field=models.PositiveIntegerField(default=0, help_text='Maximum number of children (age >= 2) without bed'),
        ),
        # Make max_children nullable and add deprecation help text
        migrations.AlterField(
            model_name='roomtype',
            name='max_children',
            field=models.PositiveIntegerField(blank=True, help_text='Deprecated: Use max_children_with_bed and max_children_without_bed instead', null=True),
        ),
        # Migrate data
        migrations.RunPython(migrate_max_children_data, reverse_migration),
    ]

