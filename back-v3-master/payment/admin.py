from django.contrib import admin
from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = [
        'payment_id', 'order', 'amount', 'status', 'authority', 'ref_id',
        'initiated_at', 'completed_at', 'created_at'
    ]
    list_filter = [
        'status', 'created_at', 'initiated_at', 'completed_at'
    ]
    search_fields = [
        'payment_id', 'order__order_number', 'authority', 'ref_id'
    ]
    readonly_fields = [
        'payment_id', 'authority', 'ref_id', 'gateway_response',
        'initiated_at', 'completed_at', 'created_at', 'updated_at'
    ]
    date_hierarchy = 'created_at'
    ordering = ['-created_at']
    
    fieldsets = (
        ('Payment Information', {
            'fields': ('payment_id', 'order', 'amount', 'status')
        }),
        ('Zarinpal Details', {
            'fields': ('authority', 'ref_id', 'callback_url')
        }),
        ('Payment Status', {
            'fields': ('error_message', 'gateway_response')
        }),
        ('Timestamps', {
            'fields': ('initiated_at', 'completed_at', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        """Optimize queryset"""
        qs = super().get_queryset(request)
        return qs.select_related('order', 'order__user')

