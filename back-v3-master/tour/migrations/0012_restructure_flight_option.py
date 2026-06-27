# Generated manually - Restructure FlightOption model
# Changes:
# 1. Change ForeignKey from TourPackageStop to TourPackage
# 2. Change route from ForeignKey to ManyToManyField
# 3. Remove departure_date_jalali, arrival_date_jalali, departure_time, arrival_time, price_add_irr fields

from django.db import migrations, models
import django.db.models.deletion


def migrate_flight_options_to_package(apps, schema_editor):
    """
    Data migration: Migrate FlightOption from stop-based to package-based.
    For each FlightOption, get the package from its stop and assign it to the package field.
    Also migrate the single route to the many-to-many routes field.
    """
    FlightOption = apps.get_model('tour', 'FlightOption')
    TransportRoute = apps.get_model('transport', 'TransportRoute')
    
    # Get all flight options that need migration
    flight_options = FlightOption.objects.all().select_related('stop')
    
    for flight_option in flight_options:
        # Get package from stop
        if flight_option.stop:
            flight_option.package_id = flight_option.stop.package_id
            flight_option.save(update_fields=['package_id'])
            
            # Migrate single route to many-to-many if route exists
            if flight_option.route_id:
                flight_option.routes.add(flight_option.route_id)


def reverse_migrate_flight_options(apps, schema_editor):
    """
    Reverse migration: This is not easily reversible without data loss.
    We'll just pass - the fields will be restored in the reverse migration.
    """
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('tour', '0011_change_departure_to_flight_option'),
        ('transport', '0001_initial'),  # Ensure transport app is migrated
    ]

    operations = [
        # Step 1: Add new package field (nullable initially)
        migrations.AddField(
            model_name='flightoption',
            name='package',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='flight_options',
                to='tour.tourpackage',
                null=True,
                blank=True
            ),
        ),
        # Step 2: Add new routes ManyToManyField
        migrations.AddField(
            model_name='flightoption',
            name='routes',
            field=models.ManyToManyField(
                related_name='flight_options',
                to='transport.transportroute',
                blank=True
            ),
        ),
        # Step 3: Migrate data
        migrations.RunPython(migrate_flight_options_to_package, reverse_migrate_flight_options),
        # Step 4: Remove old fields
        migrations.RemoveField(
            model_name='flightoption',
            name='stop',
        ),
        migrations.RemoveField(
            model_name='flightoption',
            name='route',
        ),
        migrations.RemoveField(
            model_name='flightoption',
            name='departure_date_jalali',
        ),
        migrations.RemoveField(
            model_name='flightoption',
            name='arrival_date_jalali',
        ),
        migrations.RemoveField(
            model_name='flightoption',
            name='departure_time',
        ),
        migrations.RemoveField(
            model_name='flightoption',
            name='arrival_time',
        ),
        migrations.RemoveField(
            model_name='flightoption',
            name='price_add_irr',
        ),
        # Step 5: Make package non-nullable
        migrations.AlterField(
            model_name='flightoption',
            name='package',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='flight_options',
                to='tour.tourpackage'
            ),
        ),
        # Step 6: Update Meta ordering
        migrations.AlterModelOptions(
            name='flightoption',
            options={'ordering': ['-created_at']},
        ),
    ]



