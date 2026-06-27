from .models import Flight
from locations.models import City

def flight_list_by_route(origin_name: str, dest_name: str, date: str = None) -> list[Flight]:
    qs = Flight.objects.filter(origin__name=origin_name, destination__name=dest_name)
    if date:
        qs = qs.filter(departure_time__date=date)
    return list(qs)