from django.contrib import admin
from django.utils import timezone
from django import forms
from django.db import models
import json
import logging
from datetime import timedelta, datetime
from .models import TransportCompany, TransportRoute

logger = logging.getLogger(__name__)

# =============================================================================
# TRANSPORT COMPANY ADMIN
# =============================================================================

@admin.register(TransportCompany)
class TransportCompanyAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'transport_type', 'is_active', 'total_routes', 'created_at']
    list_filter = ['transport_type', 'is_active']
    search_fields = ['name', 'code']
    fields = ['name', 'code', 'transport_type', 'website', 'is_active']
    
    def total_routes(self, obj):
        return obj.routes.count()
    total_routes.short_description = 'Total Routes'
    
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


# =============================================================================
# TRANSPORT ROUTE ADMIN
# =============================================================================

class TransportRouteAdminForm(forms.ModelForm):
    """Custom form for TransportRoute with validation"""
    
    class Meta:
        model = TransportRoute
        fields = '__all__'
    
    def clean(self):
        cleaned_data = super().clean()
        origin = cleaned_data.get('origin')
        destination = cleaned_data.get('destination')
        
        if origin and destination and origin == destination:
            raise forms.ValidationError("Origin and destination cannot be the same")
        
        return cleaned_data


@admin.register(TransportRoute)
class TransportRouteAdmin(admin.ModelAdmin):
    form = TransportRouteAdminForm
    list_display = ['route_number', 'company', 'route', 'transport_type', 'departure_time', 'arrival_time', 'duration_minutes', 'capacity', 'base_price', 'is_active']
    list_filter = ['company', 'transport_type', 'origin__country', 'destination__country', 'is_active']
    search_fields = ['route_number', 'company__name', 'company__code', 'origin__name', 'destination__name']
    fields = ['company', 'route_number', 'transport_type', 'origin', 'destination', 'departure_time', 'arrival_time', 'duration_minutes', 'capacity', 'base_price', 'is_active']
    
    def get_inlines(self, request, obj=None):
        """No inlines for routes; keep hook to avoid popup issues"""
        if request.GET.get('_popup'):
            return []
        return []
    
    def route(self, obj):
        return f"{obj.origin.name} → {obj.destination.name}"
    route.short_description = 'Route'
    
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