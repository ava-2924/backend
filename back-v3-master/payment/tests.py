from django.test import TestCase
from django.contrib.auth import get_user_model
from order.models import Order
from .models import Payment
from .services import ZarinpalPaymentGateway

User = get_user_model()


class PaymentModelTest(TestCase):
    """Test Payment model"""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            phone_number='+989123456789'
        )
    
    def test_payment_creation(self):
        """Test payment creation"""
        # Create a test order first
        order = Order.objects.create(
            order_number='TEST-001',
            user=self.user,
            total_amount=100000.00,
            status='CONFIRMED',
            payment_status='PENDING'
        )
        
        payment = Payment.objects.create(
            order=order,
            amount=100000.00
        )
        
        self.assertIsNotNone(payment.payment_id)
        self.assertEqual(payment.status, 'PENDING')
        self.assertEqual(payment.order, order)


class ZarinpalGatewayTest(TestCase):
    """Test Zarinpal gateway service"""
    
    def setUp(self):
        self.gateway = ZarinpalPaymentGateway()
    
    def test_gateway_initialization(self):
        """Test gateway initialization"""
        self.assertTrue(self.gateway.sandbox_mode)  # Should default to sandbox
        self.assertEqual(self.gateway.base_url, self.gateway.SANDBOX_BASE_URL)

