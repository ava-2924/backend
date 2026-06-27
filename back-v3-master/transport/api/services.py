from django.db.models import Q
from rest_framework import status
from provider.models import ProviderFlightOffering
from locations.models import City
from .serializers import FlightSearchSerializer
import itertools


def search_flights_service(request):
    """
    Service to search for round-trip flight combinations
    Returns outbound flights (origin→destination on departure_date) and 
    return flights (destination→origin on return_date)
    """
    try:
        # Validate input
        serializer = FlightSearchSerializer(data=request.GET)
        serializer.is_valid(raise_exception=True)
        params = serializer.validated_data
        
        # Extract parameters
        origin_name = params['origin']
        destination_name = params['destination']
        departure_date = params['departure_date_gregorian']
        return_date = params['return_date_gregorian']
        adult_passengers = params['adult_passengers']
        child_passengers = params['child_passengers']
        total_passengers = adult_passengers + child_passengers
        sort_by = params.get('sort_by', 'price_asc')
        
        # Get cities
        try:
            origin_city = City.objects.get(name__icontains=origin_name)
            destination_city = City.objects.get(name__icontains=destination_name)
        except City.DoesNotExist:
            return {
                'error': f'City not found: {origin_name} or {destination_name}'
            }, status.HTTP_400_BAD_REQUEST
        
        # Search for outbound routes (origin → destination on departure_date)
        outbound_flights = get_available_flights(
            origin_city, 
            destination_city, 
            departure_date,
            total_passengers
        )
        
        # Search for return routes (destination → origin on return_date)
        return_flights = get_available_flights(
            destination_city,
            origin_city,
            return_date,
            total_passengers
        )
        
        if not outbound_flights:
            return {
                'combinations': [],
                'search_criteria': build_search_criteria(params),
                'message': f'No outbound routes available from {origin_city.name} to {destination_city.name} on {params["original_departure_date"]}'
            }, status.HTTP_200_OK
        
        if not return_flights:
            return {
                'combinations': [],
                'search_criteria': build_search_criteria(params),
                'message': f'No return routes available from {destination_city.name} to {origin_city.name} on {params["original_return_date"]}'
            }, status.HTTP_200_OK
        
        # Create all combinations of outbound and return flights
        combinations = []
        for outbound in outbound_flights:
            for return_flight in return_flights:
                # Calculate total price
                outbound_total = float(outbound['price_per_seat']) * total_passengers
                return_total = float(return_flight['price_per_seat']) * total_passengers
                total_price = outbound_total + return_total
                
                combination = {
                    'outbound_flight': outbound,
                    'return_flight': return_flight,
                    'total_price': total_price,
                    'price_breakdown': {
                        'outbound_price': outbound_total,
                        'return_price': return_total,
                        'price_per_passenger': total_price / total_passengers if total_passengers > 0 else 0,
                        'adult_passengers': adult_passengers,
                        'child_passengers': child_passengers,
                        'currency': outbound['currency']
                    }
                }
                combinations.append(combination)
        
        # Sort combinations
        if sort_by == 'price_asc':
            combinations.sort(key=lambda x: x['total_price'])
        elif sort_by == 'price_desc':
            combinations.sort(key=lambda x: x['total_price'], reverse=True)
        
        response_data = {
            'combinations': combinations,
            'search_criteria': build_search_criteria(params),
            'total_combinations': len(combinations)
        }
        
        return response_data, status.HTTP_200_OK
        
    except Exception as e:
        return {'error': f'Server error: {str(e)}'}, status.HTTP_500_INTERNAL_SERVER_ERROR


def get_available_flights(origin_city, destination_city, flight_date, required_seats):
    """
    Get available transport routes for a specific path and date from provider offerings
    """
    flights_data = []
    
    # Find all provider route offerings for this path and date
    offerings = ProviderFlightOffering.objects.filter(
        route__origin=origin_city,
        route__destination=destination_city,
        start_date__lte=flight_date,
        end_date__gte=flight_date,
        available_seats__gte=required_seats,
        is_active=True,
        route__is_active=True
    ).select_related('route', 'route__company', 'provider').order_by('price_per_seat')
    
    # Filter offerings that operate on the requested date
    for offering in offerings:
        if offering.operates_on_date(flight_date):
            flight_data = {
                'flight_id': offering.route.id,
                'provider_flight_offering_id': offering.id,
                'flight_number': offering.route.route_number or "",
                'airline_name': offering.route.company.name,
                'airline_code': offering.route.company.code or "",
                'origin': origin_city.name,
                'destination': destination_city.name,
                'departure_time': offering.route.departure_time.strftime('%H:%M'),
                'arrival_time': offering.route.arrival_time.strftime('%H:%M') if offering.route.arrival_time else None,
                'duration_minutes': offering.route.duration_minutes or 0,
                'date': flight_date.isoformat(),
                'price_per_seat': float(offering.price_per_seat),
                'available_seats': offering.available_seats,
                'provider_name': offering.provider.name,
                'provider_id': offering.provider.id,
                'currency': 'تومان'  # Default currency
            }
            flights_data.append(flight_data)
    
    return flights_data


def build_search_criteria(params):
    """Build search criteria response"""
    return {
        'origin': params['origin'],
        'destination': params['destination'],
        'departure_date': params['original_departure_date'],
        'return_date': params['original_return_date'],
        'adult_passengers': params['adult_passengers'],
        'child_passengers': params['child_passengers'],
        'total_passengers': params['adult_passengers'] + params['child_passengers'],
        'sort_by': params.get('sort_by', 'price_asc')
    }

