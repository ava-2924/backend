from django.contrib import admin
from .models import Country, City, Area, Neighborhood

class CityInline(admin.TabularInline):
    model = City
    extra = 1

class AreaInline(admin.TabularInline):
    model = Area
    extra = 1

class NeighborhoodInline(admin.TabularInline):
    model = Neighborhood
    extra = 1

@admin.register(Country)
class CountryAdmin(admin.ModelAdmin):
    inlines = [CityInline]
    list_display = ['name', 'slug', 'iso_code']
    search_fields = ['name', 'slug', 'iso_code']
    fields = ['name', 'slug', 'iso_code',]

@admin.register(City)
class CityAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'country', 'latitude', 'longitude']
    list_filter = ['country']
    search_fields = ['name', 'slug', 'country__name']
    fields = ['country', 'name', 'slug', 'latitude', 'longitude']
    
    def get_inlines(self, request, obj=None):
        """Only show inlines when NOT in a popup"""
        if request.GET.get('_popup'):
            return []
        return [AreaInline, NeighborhoodInline]
    
    def response_add(self, request, obj, post_url_continue=None):
        """Override to properly handle popup responses"""
        if request.POST.get('_popup'):
            from django.http import HttpResponse
            return HttpResponse(
                f'<!DOCTYPE html><html><head><title></title></head><body>'
                f'<script type="text/javascript">'
                f'opener.dismissAddRelatedObjectPopup(window, "{obj.pk}", "{obj}");'
                f'</script></body></html>'
            )
        return super().response_add(request, obj, post_url_continue)
    
    def response_change(self, request, obj):
        """Override to properly handle popup responses when editing"""
        if request.POST.get('_popup'):
            from django.http import HttpResponse
            return HttpResponse(
                f'<!DOCTYPE html><html><head><title></title></head><body>'
                f'<script type="text/javascript">'
                f'opener.dismissAddRelatedObjectPopup(window, "{obj.pk}", "{obj}");'
                f'</script></body></html>'
            )
        return super().response_change(request, obj)

@admin.register(Area)
class AreaAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'city']
    list_filter = ['city__country', 'city']
    search_fields = ['name', 'city__name']
    fields = ['city', 'name', 'slug']
    
    def response_add(self, request, obj, post_url_continue=None):
        """Override to properly handle popup responses"""
        if request.POST.get('_popup'):
            from django.http import HttpResponse
            return HttpResponse(
                f'<!DOCTYPE html><html><head><title></title></head><body>'
                f'<script type="text/javascript">'
                f'opener.dismissAddRelatedObjectPopup(window, "{obj.pk}", "{obj}");'
                f'</script></body></html>'
            )
        return super().response_add(request, obj, post_url_continue)
    
    def response_change(self, request, obj):
        """Override to properly handle popup responses when editing"""
        if request.POST.get('_popup'):
            from django.http import HttpResponse
            return HttpResponse(
                f'<!DOCTYPE html><html><head><title></title></head><body>'
                f'<script type="text/javascript">'
                f'opener.dismissAddRelatedObjectPopup(window, "{obj.pk}", "{obj}");'
                f'</script></body></html>'
            )
        return super().response_change(request, obj)

@admin.register(Neighborhood)
class NeighborhoodAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'city', 'area', 'latitude', 'longitude']
    list_filter = ['city__country', 'city', 'area']
    search_fields = ['name', 'city__name', 'area__name']
    fields = ['city', 'area', 'name', 'slug', 'description', 'latitude', 'longitude']
    
    def response_add(self, request, obj, post_url_continue=None):
        """Override to properly handle popup responses"""
        if request.POST.get('_popup'):
            from django.http import HttpResponse
            return HttpResponse(
                f'<!DOCTYPE html><html><head><title></title></head><body>'
                f'<script type="text/javascript">'
                f'opener.dismissAddRelatedObjectPopup(window, "{obj.pk}", "{obj}");'
                f'</script></body></html>'
            )
        return super().response_add(request, obj, post_url_continue)
    
    def response_change(self, request, obj):
        """Override to properly handle popup responses when editing"""
        if request.POST.get('_popup'):
            from django.http import HttpResponse
            return HttpResponse(
                f'<!DOCTYPE html><html><head><title></title></head><body>'
                f'<script type="text/javascript">'
                f'opener.dismissAddRelatedObjectPopup(window, "{obj.pk}", "{obj}");'
                f'</script></body></html>'
            )
        return super().response_change(request, obj)