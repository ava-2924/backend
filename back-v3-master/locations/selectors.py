from .models import Country, City, Area

def country_list() -> list[Country]:
    return list(Country.objects.all())

def city_list_by_country(country_name: str) -> list[City]:
    return list(City.objects.filter(country__name=country_name))

def area_list_by_city(city_name: str, country_name: str) -> list[Area]:
    return list(Area.objects.filter(city__name=city_name, city__country__name=country_name))