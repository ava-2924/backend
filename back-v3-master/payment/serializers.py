from rest_framework import serializers
from .models import Payment
from order.serializers import OrderSerializer


class PaymentSerializer(serializers.ModelSerializer):
    """Serializer for Payment model"""
    order_detail = OrderSerializer(source='order', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = Payment
        fields = [
            'id', 'payment_id', 'order', 'order_detail',
            'amount', 'status', 'status_display',
            'authority', 'ref_id',
            'error_message', 'gateway_response',
            'callback_url',
            'initiated_at', 'completed_at',
            'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'payment_id', 'authority', 'ref_id',
            'initiated_at', 'completed_at',
            'created_at', 'updated_at'
        ]


class PaymentInitiateSerializer(serializers.Serializer):
    """Serializer for initiating a payment"""
    order_id = serializers.IntegerField(required=True, help_text="Order ID to pay for")
    callback_url = serializers.URLField(
        required=False,
        allow_blank=True,
        help_text="Custom callback URL (optional). If not provided, default will be used."
    )


class PaymentVerifySerializer(serializers.Serializer):
    """Serializer for verifying a payment"""
    authority = serializers.CharField(required=True, help_text="Authority code from Zarinpal")
    status = serializers.CharField(required=False, help_text="Status from Zarinpal callback (optional)")

