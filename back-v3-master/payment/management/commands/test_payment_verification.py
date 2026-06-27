"""
Management command to test payment verification task
"""
from django.core.management.base import BaseCommand
from django.utils import timezone
from payment.models import Payment
from payment.tasks import verify_payment_recurring
from datetime import timedelta
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Test payment verification task - check status and manually trigger verification'

    def add_arguments(self, parser):
        parser.add_argument(
            'payment_id',
            nargs='?',
            type=str,
            help='Payment ID to test (optional - will show all INITIATED payments if not provided)'
        )
        parser.add_argument(
            '--execute',
            action='store_true',
            help='Actually execute the verification task (default is dry-run)'
        )
        parser.add_argument(
            '--all',
            action='store_true',
            help='Check all INITIATED payments'
        )

    def handle(self, *args, **options):
        payment_id = options.get('payment_id')
        execute = options.get('execute', False)
        check_all = options.get('all', False)

        self.stdout.write(self.style.SUCCESS('\n=== Payment Verification Task Test ===\n'))

        # Check Celery connection
        self.stdout.write('1. Checking Celery connection...')
        try:
            from celery import current_app
            inspect = current_app.control.inspect()
            stats = inspect.stats()
            if stats:
                self.stdout.write(self.style.SUCCESS(f'   ✓ Celery workers are running: {list(stats.keys())}'))
            else:
                self.stdout.write(self.style.WARNING('   ⚠ No Celery workers found! Tasks will not execute.'))
                self.stdout.write('   → Start Celery worker: celery -A tourbin worker --loglevel=info')
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'   ✗ Error checking Celery: {str(e)}'))

        # Find payments to check
        if payment_id:
            try:
                payment = Payment.objects.select_related('order').get(payment_id=payment_id)
                payments = [payment]
            except Payment.DoesNotExist:
                self.stdout.write(self.style.ERROR(f'\n✗ Payment with ID {payment_id} not found!'))
                return
        elif check_all:
            payments = Payment.objects.filter(
                status='INITIATED',
                authority__isnull=False
            ).select_related('order').order_by('-created_at')
            self.stdout.write(f'\n2. Found {payments.count()} INITIATED payments to check\n')
        else:
            # Show all INITIATED payments
            payments = Payment.objects.filter(
                status='INITIATED',
                authority__isnull=False
            ).select_related('order').order_by('-created_at')[:10]
            
            if payments.exists():
                self.stdout.write(f'\n2. Found {payments.count()} INITIATED payments (showing first 10):\n')
                for p in payments:
                    time_ago = timezone.now() - p.initiated_at if p.initiated_at else None
                    mins_ago = time_ago.total_seconds() / 60 if time_ago else 'N/A'
                    self.stdout.write(f'   - {p.payment_id} | Order: {p.order.order_number} | Initiated: {mins_ago:.1f} min ago')
                self.stdout.write('\n   Use --all to check all, or provide payment_id to check specific one')
                return
            else:
                self.stdout.write(self.style.WARNING('\n   No INITIATED payments found'))
                return

        # Check each payment
        for payment in payments:
            self.stdout.write(f'\n{"="*60}')
            self.stdout.write(f'Payment ID: {payment.payment_id}')
            self.stdout.write(f'Order: {payment.order.order_number}')
            self.stdout.write(f'Status: {payment.status}')
            self.stdout.write(f'Amount: {payment.amount}')
            self.stdout.write(f'Authority: {payment.authority}')
            
            if payment.initiated_at:
                time_since = timezone.now() - payment.initiated_at
                minutes_ago = time_since.total_seconds() / 60
                self.stdout.write(f'Initiated: {minutes_ago:.1f} minutes ago')
                
                from django.conf import settings
                expiration_minutes = getattr(settings, 'PAYMENT_LINK_EXPIRATION_MINUTES', 30)
                remaining = expiration_minutes - minutes_ago
                if remaining > 0:
                    self.stdout.write(self.style.SUCCESS(f'   ⏱ Link expires in: {remaining:.1f} minutes'))
                else:
                    self.stdout.write(self.style.ERROR(f'   ✗ Link expired {abs(remaining):.1f} minutes ago'))
            else:
                self.stdout.write(self.style.ERROR('   ✗ No initiated_at timestamp!'))

            # Test the task
            if execute:
                self.stdout.write('\n   Executing verification task...')
                try:
                    # Call task directly (synchronously) for testing
                    result = verify_payment_recurring(payment.payment_id, 0)
                    self.stdout.write(f'   Result: {result}')
                    
                    # Refresh payment from DB
                    payment.refresh_from_db()
                    self.stdout.write(f'\n   Updated Status: {payment.status}')
                    if payment.status == 'SUCCESS':
                        self.stdout.write(self.style.SUCCESS(f'   ✓ Payment verified! RefID: {payment.ref_id}'))
                    elif payment.status == 'FAILED':
                        self.stdout.write(self.style.ERROR(f'   ✗ Payment failed: {payment.error_message}'))
                except Exception as e:
                    self.stdout.write(self.style.ERROR(f'   ✗ Error executing task: {str(e)}'))
                    import traceback
                    self.stdout.write(traceback.format_exc())
            else:
                self.stdout.write('\n   [DRY RUN] Use --execute to actually run the verification')
                self.stdout.write('   To schedule async task: verify_payment_recurring.delay(payment_id)')

        self.stdout.write('\n' + '='*60 + '\n')
        
        if not execute:
            self.stdout.write(self.style.WARNING('\n⚠ DRY RUN MODE - No actual verification was performed'))
            self.stdout.write('   Add --execute flag to actually run the verification\n')

