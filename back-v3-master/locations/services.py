from .models import Country, City, Area

def country_create(name: str, iso_code: str) -> Country:
    country, created = Country.objects.get_or_create(name=name, defaults={'iso_code': iso_code})
    if not created:
        raise ValueError(f"Country '{name}' already exists.")
    return country

def city_create(name: str, country_name: str) -> City:
    country = Country.objects.get(name=country_name)
    city, created = City.objects.get_or_create(name=name, country=country)
    if not created:
        raise ValueError(f"City '{name}' in '{country_name}' already exists.")
    return city

def area_create(name: str, city_name: str, country_name: str) -> Area:
    city = City.objects.get(name=city_name, country__name=country_name)
    area, created = Area.objects.get_or_create(name=name, city=city)
    if not created:
        raise ValueError(f"Area '{name}' in '{city_name}' already exists.")
    return area