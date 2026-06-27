# Generated manually to remove default arrangement fields that were reverted
# This migration safely removes fields if they exist, or does nothing if they don't

from django.db import migrations


def remove_fields_if_exist(apps, schema_editor):
    """Safely remove fields if they exist in the database"""
    db = schema_editor.connection.alias
    with schema_editor.connection.cursor() as cursor:
        # Check if columns exist and remove them
        table_name = 'accommodations_roomtype'
        columns_to_remove = [
            'default_adults',
            'default_children', 
            'default_children_without_bed',
            'default_infants'
        ]
        
        for column in columns_to_remove:
            cursor.execute("""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_name=%s AND column_name=%s
            """, [table_name, column])
            if cursor.fetchone():
                cursor.execute(f'ALTER TABLE {table_name} DROP COLUMN {column}')


def reverse_migration(apps, schema_editor):
    """Reverse migration - add fields back if needed"""
    # This is a no-op since we're removing fields
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('accommodations', '0002_roomtype_extra_bed_possible_roomtype_max_adults_and_more'),
    ]

    operations = [
        migrations.RunPython(remove_fields_if_exist, reverse_migration),
    ]

