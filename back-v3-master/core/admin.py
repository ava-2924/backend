# core/admin.py
from django.contrib import admin
from django.utils.html import format_html
from .models import Tag

@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'color_display', 'is_active', 'hotels_count', 'created_at']
    list_filter = ['is_active', 'created_at']
    search_fields = ['name', 'description']
    fields = ['name', 'slug', 'description', 'color', 'is_active']
    readonly_fields = ['slug']
    ordering = ['name']
    
    def color_display(self, obj):
        """Display color with visual indicator"""
        if obj.color:
            return format_html(
                '<span style="background-color: {}; color: white; padding: 2px 6px; border-radius: 3px;">{}</span>',
                obj.color, obj.color
            )
        return "-"
    color_display.short_description = 'Color'
    
    def hotels_count(self, obj):
        """Count hotels using this tag"""
        if not obj or not obj.pk:
            return format_html('<span style="color: gray;">-</span>')
        
        try:
            count = obj.hotels.count()
            if count > 0:
                return format_html('<span style="color: green;">{}</span>', count)
            return format_html('<span style="color: gray;">0</span>')
        except Exception:
            return format_html('<span style="color: gray;">-</span>')
    hotels_count.short_description = 'Hotels'
    hotels_count.admin_order_field = 'hotels__count'
    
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