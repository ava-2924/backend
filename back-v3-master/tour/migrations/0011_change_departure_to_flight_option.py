# Generated manually - Change Departure ForeignKey from TourPackage to FlightOption

from django.db import migrations, models
import django.db.models.deletion


def populate_flight_option_for_departures(apps, schema_editor):
    """
    Data migration: Populate flight_option for existing Departure records.
    For each Departure, we'll try to find a FlightOption from the same package.
    If no FlightOption exists, we'll create one for the first stop of the package.
    """
    Departure = apps.get_model('tour', 'Departure')
    FlightOption = apps.get_model('tour', 'FlightOption')
    TourPackageStop = apps.get_model('tour', 'TourPackageStop')
    
    # Get all departures that need migration (those with null flight_option)
    # At this point, package field still exists, so we can access package_id
    departures = Departure.objects.filter(flight_option__isnull=True)
    
    for departure in departures:
        # Get the package_id from the old relationship
        # The package_id field should still exist at this point in the migration
        package_id = None
        try:
            # Access the package_id directly (Django ForeignKeys have _id attribute)
            package_id = departure.package_id
        except (AttributeError, ValueError):
            # If package_id doesn't exist, skip this departure
            continue
        
        if not package_id:
            continue
        
        # Get the first stop of the package
        first_stop = TourPackageStop.objects.filter(package_id=package_id).order_by('stop_order').first()
        
        if first_stop:
            # Try to get an existing FlightOption for this stop
            flight_option = FlightOption.objects.filter(stop_id=first_stop.id).first()
            
            if not flight_option:
                # Create a FlightOption for the first stop if none exists
                flight_option = FlightOption.objects.create(
                    stop_id=first_stop.id,
                    departure_date_jalali=departure.departure_date_jalali,
                    price_add_irr=0
                )
            
            # Assign the flight_option to the departure using the _id field
            departure.flight_option_id = flight_option.id
            departure.save(update_fields=['flight_option_id'])
        else:
            # If no stops exist, we can't create a valid FlightOption
            # Delete this departure as it's invalid
            departure.delete()


def reverse_populate_flight_option(apps, schema_editor):
    """
    Reverse migration: This is not easily reversible, so we'll just pass.
    The package field will be restored in the reverse migration.
    """
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('tour', '0010_change_flightoption_dates_to_jalali'),
    ]

    operations = [
        # Step 1: Add the new flight_option field (nullable initially to allow data migration)
        migrations.AddField(
            model_name='departure',
            name='flight_option',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='departures',
                to='tour.flightoption',
                null=True,  # Temporarily nullable for data migration
                blank=True
            ),
        ),
        # Step 2: Populate flight_option for existing Departure records
        migrations.RunPython(populate_flight_option_for_departures, reverse_populate_flight_option),
        # Step 3: Remove the old package field
        migrations.RemoveField(
            model_name='departure',
            name='package',
        ),
        # Step 4: Make flight_option non-nullable (now safe since all records have it)
        migrations.AlterField(
            model_name='departure',
            name='flight_option',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='departures',
                to='tour.flightoption'
            ),
        ),
    ]

