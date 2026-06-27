from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone
from decimal import Decimal
from core.models import TimeStampedModel


class Payment(TimeStampedModel):
    """
    Payment transaction model for Zarinpal payments
    """
    PAYMENT_STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('INITIATED', 'Payment Initiated'),
        ('PROCESSING', 'Processing'),
        ('SUCCESS', 'Success'),
        ('FAILED', 'Failed'),
        ('CANCELLED', 'Cancelled'),
        ('REFUNDED', 'Refunded'),
    ]
    
    # Payment identification
    payment_id = models.CharField(
        max_length=100,
        unique=True,
        help_text="Unique payment ID (auto-generated)"
    )
    
    # Related order
    order = models.ForeignKey(
        'order.Order',
        on_delete=models.CASCADE,
        related_name='payments',
        help_text="Order associated with this payment"
    )
    
    # Payment details
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        help_text="Payment amount in Toman (IRR/10)"
    )
    
    status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default='PENDING',
        help_text="Payment status"
    )
    
    # Zarinpal specific fields
    authority = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        help_text="Zarinpal authority code (returned after payment initiation)"
    )
    
    ref_id = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        help_text="Zarinpal reference ID (returned after successful payment)"
    )
    
    # Payment gateway response
    gateway_response = models.JSONField(
        default=dict,
        blank=True,
        help_text="Raw response from payment gateway"
    )
    
    # Error information
    error_message = models.TextField(
        blank=True,
        null=True,
        help_text="Error message if payment failed"
    )
    
    # Callback information
    callback_url = models.URLField(
        blank=True,
        null=True,
        help_text="Callback URL for payment verification"
    )
    
    # Timestamps
    initiated_at = models.DateTimeField(
        blank=True,
        null=True,
        help_text="When payment was initiated"
    )
    
    completed_at = models.DateTimeField(
        blank=True,
        null=True,
        help_text="When payment was completed"
    )
    
    class Meta:
        verbose_name = 'Payment'
        verbose_name_plural = 'Payments'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['payment_id']),
            models.Index(fields=['order', 'status']),
            models.Index(fields=['authority']),
        ]
    
    def __str__(self):
        return f"Payment {self.payment_id} - {self.order.order_number} - {self.get_status_display()}"
    
    def clean(self):
        """Validate payment amount"""
        if self.amount <= 0:
            raise ValidationError("Payment amount must be greater than zero")
    
    def save(self, *args, **kwargs):
        """Auto-generate payment_id if not provided"""
        if not self.payment_id:
            import uuid
            self.payment_id = f"PAY-{uuid.uuid4().hex[:12].upper()}"
        self.full_clean()
        super().save(*args, **kwargs)
    
    def mark_as_initiated(self, authority):
        """Mark payment as initiated with authority code"""
        # Ensure authority is exactly 36 characters (Zarinpal requirement)
        if len(authority) != 36:
            if len(authority) > 36:
                authority = authority[:36]
            else:
                authority = authority.ljust(36, '0')
        
        self.status = 'INITIATED'
        self.authority = authority
        self.initiated_at = timezone.now()
        self.save(update_fields=['status', 'authority', 'initiated_at'])
    
    def mark_as_success(self, ref_id, gateway_response=None):
        """Mark payment as successful"""
        self.status = 'SUCCESS'
        self.ref_id = ref_id
        self.completed_at = timezone.now()
        if gateway_response:
            self.gateway_response = gateway_response
        self.save(update_fields=['status', 'ref_id', 'completed_at', 'gateway_response'])
        
        # Update order payment status
        self.order.payment_status = 'PAID'
        self.order.status = 'PAID'
        self.order.save(update_fields=['payment_status', 'status'])
    
    def mark_as_failed(self, error_message, gateway_response=None):
        """Mark payment as failed"""
        self.status = 'FAILED'
        self.error_message = error_message
        self.completed_at = timezone.now()
        if gateway_response:
            self.gateway_response = gateway_response
        self.save(update_fields=['status', 'error_message', 'completed_at', 'gateway_response'])
        
        # Update order payment status
        self.order.payment_status = 'FAILED'
        self.order.save(update_fields=['payment_status'])

