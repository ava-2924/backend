import requests
from .models import Airline, Flight
from locations.models import City
# import environ

def airline_create(name: str, code: str) -> Airline:
    airline, created = Airline.objects.get_or_create(name=name, defaults={'code': code})
    if not created:
        raise ValueError(f"Airline '{name}' exists.")
    return airline

def flight_create(airline_code: str, origin_name: str, dest_name: str, dep_time: str, arr_time: str, price: float) -> Flight:
    airline = Airline.objects.get(code=airline_code)
    origin = City.objects.get(name=origin_name)
    dest = City.objects.get(name=dest_name)
    flight = Flight.objects.create(
        airline=airline, origin=origin, destination=dest,
        departure_time=dep_time, arrival_time=arr_time, price=price
    )
    return flight

# def fetch_flights_from_api(origin: str, dest: str, date: str) -> list[dict]:
#     # Stub for AviationStack or similar
#     api_key = environ('AVIATIONSTACK_API_KEY')  # From config.env
#     url = f"http://api.aviationstack.com/v1/flights?access_key={api_key}&dep_iata={origin}&arr_iata={dest}&flight_date={date}"
#     response = requests.get(url)
#     if response.status_code == 200:
#         data = response.json().get('data', [])
#         return [{'flight_number': f['flight']['iata'], 'price': f.get('price', 100)} for f in data[:5]]  # Top 5
#     return []  # Fallback empty