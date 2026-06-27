from rest_framework import serializers
from locations.models import Country, City, Area

class CountrySerializer(serializers.ModelSerializer):
    class Meta:
        model = Country
        fields = ['id', 'name', 'english_name', 'iso_code', 'slug']

class CitySerializer(serializers.ModelSerializer):
    country = CountrySerializer(read_only=True)
    country_name = serializers.CharField(write_only=True, source='country.name')

    class Meta:
        model = City
        fields = ['id', 'name', 'english_name', 'country', 'country_name', 'slug', 'latitude', 'longitude']

    def create(self, validated_data):
        country_data = validated_data.pop('country')
        country = Country.objects.get(name=country_data['name'])
        validated_data['country'] = country
        return City.objects.create(**validated_data)

class AreaSerializer(serializers.ModelSerializer):
    city = CitySerializer(read_only=True)
    city_name = serializers.CharField(write_only=True, source='city.name')
    country_name = serializers.CharField(write_only=True, source='city.country.name')

    class Meta:
        model = Area
        fields = ['id', 'name', 'city', 'city_name', 'country_name', 'slug', 'description']