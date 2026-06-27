"""
Signals for payment app
Automatically create payment when order status changes to CONFIRMED
"""
from django.db.models.signals import post_save
from django.dispatch import receiver
from order.models import Order
from .models import Payment
import logging

logger = logging.getLogger(__name__)


@receiver(post_save, sender=Order)
def create_payment_on_order_confirmed(sender, instance, created, **kwargs):
    """
    Create a payment record when order status changes to CONFIRMED
    """
    # Only process if order status is CONFIRMED and payment_status is PENDING
    if instance.status == 'CONFIRMED' and instance.payment_status == 'PENDING':
        # Check if payment already exists
        existing_payment = Payment.objects.filter(
            order=instance,
            status__in=['PENDING', 'INITIATED', 'PROCESSING', 'SUCCESS']
        ).first()
        
        if not existing_payment:
            # Create payment record
            payment = Payment.objects.create(
                order=instance,
                amount=instance.total_amount,
                status='PENDING',
                callback_url=None  # Will be set when payment is initiated
            )
            logger.info(f"Payment record created for order {instance.order_number}: {payment.payment_id}")
        else:
            logger.debug(f"Payment already exists for order {instance.order_number}: {existing_payment.payment_id}")

