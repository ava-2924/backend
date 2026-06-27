"""
Celery tasks for payment app
"""
from celery import shared_task
from django.utils import timezone
from django.conf import settings
from datetime import timedelta
import logging

from .models import Payment
from .services import get_zarinpal_gateway

logger = logging.getLogger(__name__)

# Payment link expiration time (Zarinpal payment links typically expire after 30 minutes)
PAYMENT_LINK_EXPIRATION_MINUTES = getattr(settings, 'PAYMENT_LINK_EXPIRATION_MINUTES', 30)
# Interval between payment status checks
PAYMENT_CHECK_INTERVAL_SECONDS = getattr(settings, 'PAYMENT_CHECK_INTERVAL_SECONDS', 120)  # 2 minutes


@shared_task(name='payment.verify_payment_recurring', max_retries=3)
def verify_payment_recurring(payment_id, check_count=0):
    """
    Recurring task to verify a single payment and reschedule itself until payment is verified or expired.
    
    This task is scheduled when a payment is initiated and checks the payment status
    every 2 minutes until:
    - Payment is verified (status becomes SUCCESS)
    - Payment link expires (30 minutes after initiation)
    - Payment is manually cancelled/failed
    
    Args:
        payment_id: The payment_id of the payment to verify
        check_count: Number of times this payment has been checked (for tracking)
    
    Returns:
        dict: Result of verification
    """
    logger.info(f"[PAYMENT_VERIFY] Starting verification check for payment {payment_id} (check #{check_count + 1})")
    
    try:
        payment = Payment.objects.select_related('order').get(payment_id=payment_id)
        logger.info(f"[PAYMENT_VERIFY] Payment {payment_id} found. Status: {payment.status}, Authority: {payment.authority}")
    except Payment.DoesNotExist:
        logger.error(f"[PAYMENT_VERIFY] Payment with payment_id {payment_id} not found. Stopping recurring check.")
        return {'success': False, 'error': 'Payment not found', 'stop_checking': True}
    except Exception as e:
        logger.error(f"[PAYMENT_VERIFY] Error retrieving payment {payment_id}: {str(e)}", exc_info=True)
        return {'success': False, 'error': str(e), 'stop_checking': True}
    
    # Check if payment is no longer in INITIATED status (already verified, failed, etc.)
    if payment.status != 'INITIATED':
        logger.info(
            f"Payment {payment_id} is no longer in INITIATED status "
            f"(current: {payment.status}). Stopping recurring check."
        )
        return {
            'success': True,
            'status': payment.status,
            'stop_checking': True,
            'message': f'Payment already in {payment.status} status'
        }
    
    if not payment.authority:
        logger.error(f"Payment {payment_id} does not have an authority code. Stopping recurring check.")
        return {'success': False, 'error': 'Payment does not have an authority code', 'stop_checking': True}
    
    # Check if payment link has expired
    if not payment.initiated_at:
        logger.error(f"Payment {payment_id} does not have initiated_at timestamp. Stopping recurring check.")
        return {'success': False, 'error': 'Payment missing initiated_at timestamp', 'stop_checking': True}
    
    time_since_initiated = timezone.now() - payment.initiated_at
    
    if time_since_initiated > timedelta(minutes=PAYMENT_LINK_EXPIRATION_MINUTES):
        # Payment link has expired
        logger.warning(
            f"Payment {payment_id} link has expired "
            f"(initiated {time_since_initiated.total_seconds() / 60:.1f} minutes ago). "
            f"Marking as failed and stopping recurring check."
        )
        payment.mark_as_failed(
            error_message=f"Payment link expired after {PAYMENT_LINK_EXPIRATION_MINUTES} minutes without payment completion.",
            gateway_response={}
        )
        return {
            'success': False,
            'status': 'FAILED',
            'stop_checking': True,
            'error': 'Payment link expired'
        }
    
    # Verify payment with Zarinpal
    gateway = get_zarinpal_gateway()
    
    try:
        result = gateway.verify_payment(
            authority=payment.authority,
            amount=payment.amount
        )
        
        if result['success']:
            # Payment was successful - update status and stop checking
            payment.mark_as_success(
                ref_id=result['ref_id'],
                gateway_response=result.get('gateway_response', {})
            )
            logger.info(
                f"Payment {payment_id} verified successfully via recurring check "
                f"(check #{check_count + 1}). RefID: {result['ref_id']}"
            )
            return {
                'success': True,
                'ref_id': result['ref_id'],
                'status': 'SUCCESS',
                'stop_checking': True,
                'check_count': check_count + 1
            }
        else:
            # Payment verification failed - payment not completed yet
            error_message = result.get('error', 'Payment verification failed')
            error_code = result.get('error_code')
            
            logger.info(
                f"Payment {payment_id} not yet completed (check #{check_count + 1}). "
                f"Error: {error_message}. Will check again in {PAYMENT_CHECK_INTERVAL_SECONDS} seconds."
            )
            
            # Reschedule this task for another check in 2 minutes
            verify_payment_recurring.apply_async(
                args=[payment_id, check_count + 1],
                countdown=PAYMENT_CHECK_INTERVAL_SECONDS
            )
            
            return {
                'success': False,
                'status': 'INITIATED',
                'stop_checking': False,
                'error': error_message,
                'error_code': error_code,
                'check_count': check_count + 1,
                'next_check_in': PAYMENT_CHECK_INTERVAL_SECONDS,
                'time_remaining': PAYMENT_LINK_EXPIRATION_MINUTES * 60 - time_since_initiated.total_seconds()
            }
    
    except Exception as e:
        logger.error(
            f"Error verifying payment {payment_id} (check #{check_count + 1}): {str(e)}",
            exc_info=True
        )
        
        # Retry on transient errors
        if check_count < 3:  # Don't retry more than 3 times for errors
            logger.info(f"Retrying payment verification for {payment_id} in {PAYMENT_CHECK_INTERVAL_SECONDS} seconds")
            verify_payment_recurring.apply_async(
                args=[payment_id, check_count + 1],
                countdown=PAYMENT_CHECK_INTERVAL_SECONDS
            )
            return {
                'success': False,
                'status': 'INITIATED',
                'stop_checking': False,
                'error': str(e),
                'retrying': True
            }
        else:
            logger.error(f"Max retries reached for payment {payment_id}. Stopping recurring check.")
            return {
                'success': False,
                'error': str(e),
                'stop_checking': True,
                'max_retries_reached': True
            }


@shared_task(name='payment.verify_pending_payments')
def verify_pending_payments():
    """
    Backup periodic task to verify payments that are in INITIATED status
    but haven't been verified yet.
    
    This is a fallback task that runs periodically (every 10 minutes) to catch
    any payments that might have been missed by the recurring task system.
    
    Note: The primary verification mechanism is the recurring task scheduled
    per payment. This task serves as a backup.
    """
    time_threshold = timezone.now() - timedelta(minutes=10)
    
    pending_payments = Payment.objects.filter(
        status='INITIATED',
        initiated_at__lt=time_threshold,
        authority__isnull=False
    ).select_related('order')
    
    verified_count = 0
    failed_count = 0
    skipped_count = 0
    
    if pending_payments.count() == 0:
        return {'verified': 0, 'failed': 0, 'skipped': 0, 'total_checked': 0}
    
    logger.info(f"[BACKUP] Checking {pending_payments.count()} pending payments for verification")
    
    gateway = get_zarinpal_gateway()
    
    for payment in pending_payments:
        try:
            # Check if expired
            time_since_initiated = timezone.now() - payment.initiated_at
            if time_since_initiated > timedelta(minutes=PAYMENT_LINK_EXPIRATION_MINUTES):
                payment.mark_as_failed(
                    error_message=f"Payment link expired after {PAYMENT_LINK_EXPIRATION_MINUTES} minutes.",
                    gateway_response={}
                )
                failed_count += 1
                continue
            
            # Verify payment with Zarinpal
            result = gateway.verify_payment(
                authority=payment.authority,
                amount=payment.amount
            )
            
            if result['success']:
                payment.mark_as_success(
                    ref_id=result['ref_id'],
                    gateway_response=result.get('gateway_response', {})
                )
                verified_count += 1
                logger.info(
                    f"[BACKUP] Payment {payment.payment_id} verified successfully. "
                    f"RefID: {result['ref_id']}"
                )
            else:
                skipped_count += 1
        
        except Exception as e:
            logger.error(
                f"[BACKUP] Error verifying payment {payment.payment_id}: {str(e)}",
                exc_info=True
            )
            skipped_count += 1
    
    logger.info(
        f"[BACKUP] Payment verification task completed. "
        f"Verified: {verified_count}, Failed: {failed_count}, Skipped: {skipped_count}"
    )
    
    return {
        'verified': verified_count,
        'failed': failed_count,
        'skipped': skipped_count,
        'total_checked': pending_payments.count()
    }

