from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from django.conf import settings
from django.urls import reverse
import logging

from .models import Payment
from .serializers import PaymentSerializer, PaymentInitiateSerializer, PaymentVerifySerializer
from .services import get_zarinpal_gateway, is_valid_authority
from .tasks import verify_payment_recurring
from order.models import Order

logger = logging.getLogger(__name__)


class PaymentInitiateAPIView(APIView):
    """
    API endpoint to initiate a payment for an order
    """
    permission_classes = [IsAuthenticated]
    
    @swagger_auto_schema(
        operation_summary="Initiate payment for an order",
        operation_description="""
        Initiate a payment request for an order using Zarinpal payment gateway.
        
        **Authentication Required:** Yes (JWT token)
        
        **Requirements:**
        - Order must belong to the authenticated user
        - Order status must be 'CONFIRMED'
        - Order payment_status must be 'PENDING'
        
        **Response:**
        Returns payment URL that should be opened in browser to complete payment.
        """,
        request_body=PaymentInitiateSerializer,
        responses={
            200: openapi.Response(
                description="Payment initiated successfully",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'payment_id': openapi.Schema(type=openapi.TYPE_STRING),
                        'authority': openapi.Schema(type=openapi.TYPE_STRING),
                        'payment_url': openapi.Schema(type=openapi.TYPE_STRING),
                        'message': openapi.Schema(type=openapi.TYPE_STRING),
                    }
                )
            ),
            400: "Bad Request - Validation Error",
            404: "Order not found",
            403: "Order does not belong to user or is not ready for payment"
        }
    )
    def post(self, request):
        serializer = PaymentInitiateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        order_id = serializer.validated_data['order_id']
        custom_callback_url = serializer.validated_data.get('callback_url')
        
        # Get order
        try:
            order = Order.objects.get(id=order_id, user=request.user)
        except Order.DoesNotExist:
            return Response(
                {'error': 'Order not found or does not belong to you'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Check if order is ready for payment
        if order.status != 'CONFIRMED':
            return Response(
                {'error': f'Order status must be CONFIRMED. Current status: {order.status}'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if order.payment_status != 'PENDING':
            return Response(
                {'error': f'Order payment status must be PENDING. Current status: {order.payment_status}'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Check if there's already a pending payment
        existing_payment = Payment.objects.filter(
            order=order,
            status__in=['PENDING', 'INITIATED', 'PROCESSING']
        ).first()
        
        if existing_payment:
            # Return existing payment URL if available and valid
            if existing_payment.authority:
                gateway = get_zarinpal_gateway()
                # Ensure authority is exactly 36 characters
                authority = existing_payment.authority
                if len(authority) != 36:
                    if len(authority) > 36:
                        authority = authority[:36]
                    else:
                        authority = authority.ljust(36, '0')
                
                # Validate authority format - don't allow mock format if not in mock mode
                allow_mock = gateway.mock_mode
                is_valid = is_valid_authority(authority, allow_mock_format=allow_mock)
                
                if not is_valid:
                    # Invalid authority (e.g., all zeros or mock format in real mode), mark old payment as failed and create new one
                    logger.warning(f"Existing payment has invalid authority '{authority}'. Mock mode: {gateway.mock_mode}. Marking as failed and creating new payment.")
                    existing_payment.mark_as_failed("Invalid authority format, creating new payment")
                    existing_payment = None  # Force creation of new payment
                elif not gateway.mock_mode and authority.startswith('A') and len(authority[1:].strip('0')) <= 4:
                    # Additional check: if not in mock mode and authority looks like mock (A + mostly zeros + short hex), reject it
                    logger.warning(f"Existing payment has mock-style authority '{authority}' but mock mode is disabled. Marking as failed and creating new payment.")
                    existing_payment.mark_as_failed("Mock authority detected in real mode, creating new payment")
                    existing_payment = None  # Force creation of new payment
                else:
                    # Valid authority, return existing payment
                    # Build payment URL according to Zarinpal documentation
                    # Production: https://www.zarinpal.com/pg/StartPay/{authority}
                    # Sandbox: https://sandbox.zarinpal.com/pg/StartPay/{authority}
                    if gateway.sandbox_mode:
                        payment_url = f"https://sandbox.zarinpal.com/pg/StartPay/{authority}?gateway=ZarinGate"
                    else:
                        payment_url = f"https://www.zarinpal.com/pg/StartPay/{authority}"
                    
                    # Ensure recurring verification task is scheduled for INITIATED payments
                    if existing_payment.status == 'INITIATED' and existing_payment.initiated_at:
                        from django.utils import timezone
                        from datetime import timedelta
                        from django.conf import settings
                        
                        expiration_minutes = getattr(settings, 'PAYMENT_LINK_EXPIRATION_MINUTES', 30)
                        time_since_initiated = timezone.now() - existing_payment.initiated_at
                        
                        # Only schedule if payment hasn't expired
                        if time_since_initiated < timedelta(minutes=expiration_minutes):
                            # Schedule recurring verification task (idempotent - task checks status before proceeding)
                            verify_payment_recurring.apply_async(
                                args=[existing_payment.payment_id, 0],
                                countdown=120  # First check after 2 minutes
                            )
                            logger.info(
                                f"Ensured recurring payment verification is scheduled for existing payment {existing_payment.payment_id}"
                            )
                    
                    return Response({
                        'payment_id': existing_payment.payment_id,
                        'authority': authority,
                        'payment_url': payment_url,
                        'message': 'Using existing payment request'
                    }, status=status.HTTP_200_OK)
        
        # Create payment record
        payment = Payment.objects.create(
            order=order,
            amount=order.total_amount,
            status='PENDING',
            callback_url=custom_callback_url or self._get_default_callback_url(request)
        )
        
        # Initiate payment with Zarinpal
        gateway = get_zarinpal_gateway()
        
        # Get customer contact info
        mobile = str(order.user.phone_number) if hasattr(order.user, 'phone_number') else None
        email = order.user.email if order.user.email else None
        
        description = f"Payment for order {order.order_number}"
        
        result = gateway.initiate_payment(
            amount=payment.amount,
            description=description,
            callback_url=payment.callback_url,
            mobile=mobile,
            email=email
        )
        
        if result['success']:
            # Update payment with authority
            payment.mark_as_initiated(result['authority'])
            payment.gateway_response = result.get('gateway_response', {})
            payment.save(update_fields=['gateway_response'])
            
            # Schedule recurring payment verification task
            # First check after 2 minutes, then continues checking every 2 minutes until verified or expired
            try:
                task_result = verify_payment_recurring.apply_async(
                    args=[payment.payment_id, 0],
                    countdown=120  # First check after 2 minutes
                )
                logger.info(
                    f"Scheduled recurring payment verification for payment {payment.payment_id}. "
                    f"Task ID: {task_result.id}. First check in 2 minutes, then every 2 minutes until verified or expired."
                )
            except Exception as e:
                # Log error but don't fail the payment initiation
                logger.error(
                    f"Failed to schedule recurring payment verification for payment {payment.payment_id}: {str(e)}",
                    exc_info=True
                )
                # Try to schedule using delay method as fallback
                try:
                    verify_payment_recurring.delay(payment.payment_id, 0)
                    logger.info(f"Successfully scheduled payment verification using delay() method")
                except Exception as e2:
                    logger.error(
                        f"Failed to schedule payment verification using delay() method: {str(e2)}. "
                        f"Celery worker may not be running or task not registered."
                    )
            
            return Response({
                'payment_id': payment.payment_id,
                'authority': result['authority'],
                'payment_url': result['payment_url'],
                'message': 'Payment initiated successfully. Redirect user to payment_url.'
            }, status=status.HTTP_200_OK)
        else:
            # Mark payment as failed
            payment.mark_as_failed(result.get('error', 'Payment initiation failed'), result.get('gateway_response'))
            
            return Response({
                'error': result.get('error', 'Payment initiation failed'),
                'payment_id': payment.payment_id
            }, status=status.HTTP_400_BAD_REQUEST)
    
    def _get_default_callback_url(self, request):
        """Get default callback URL"""
        # Use request to build absolute URL
        scheme = request.scheme
        host = request.get_host()
        return f"{scheme}://{host}/api/payment/verify/"


class PaymentVerifyAPIView(APIView):
    """
    API endpoint to verify a payment after callback from Zarinpal
    """
    permission_classes = [IsAuthenticated]
    
    @swagger_auto_schema(
        operation_summary="Verify payment after Zarinpal callback",
        operation_description="""
        Verify a payment after user returns from Zarinpal payment page.
        
        **Authentication Required:** Yes (JWT token)
        
        **Query Parameters:**
        - `authority`: Authority code from Zarinpal callback
        - `Status`: Status from Zarinpal callback (optional)
        
        **Response:**
        Returns payment verification result and order details.
        """,
        manual_parameters=[
            openapi.Parameter(
                'authority',
                openapi.IN_QUERY,
                description="Authority code from Zarinpal callback",
                type=openapi.TYPE_STRING,
                required=True
            ),
            openapi.Parameter(
                'Status',
                openapi.IN_QUERY,
                description="Status from Zarinpal callback (OK, NOK, etc.)",
                type=openapi.TYPE_STRING,
                required=False
            ),
        ],
        responses={
            200: openapi.Response(
                description="Payment verification result",
                schema=PaymentSerializer
            ),
            400: "Bad Request - Invalid authority or payment failed",
            404: "Payment not found"
        }
    )
    def get(self, request):
        authority = request.query_params.get('authority')
        zarinpal_status = request.query_params.get('Status', '')
        
        if not authority:
            return Response(
                {'error': 'Authority parameter is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Ensure authority is exactly 36 characters (Zarinpal requirement)
        if len(authority) != 36:
            if len(authority) > 36:
                authority = authority[:36]
            else:
                authority = authority.ljust(36, '0')
        
        # Get payment by authority
        try:
            payment = Payment.objects.select_related('order').get(authority=authority)
        except Payment.DoesNotExist:
            return Response(
                {'error': 'Payment not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Check if payment belongs to authenticated user
        if payment.order.user != request.user:
            return Response(
                {'error': 'Payment does not belong to you'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Check if already verified
        if payment.status == 'SUCCESS':
            return Response({
                'message': 'Payment already verified',
                'payment': PaymentSerializer(payment).data,
                'order': payment.order.order_number
            }, status=status.HTTP_200_OK)
        
        # Check Zarinpal status
        if zarinpal_status and zarinpal_status.upper() != 'OK':
            payment.mark_as_failed(f"Zarinpal returned status: {zarinpal_status}")
            return Response({
                'error': 'Payment was cancelled or failed',
                'payment': PaymentSerializer(payment).data
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Verify payment with Zarinpal
        gateway = get_zarinpal_gateway()
        result = gateway.verify_payment(
            authority=authority,
            amount=payment.amount
        )
        
        if result['success']:
            # Mark payment as successful
            payment.mark_as_success(
                ref_id=result['ref_id'],
                gateway_response=result.get('gateway_response', {})
            )
            
            return Response({
                'message': 'Payment verified successfully',
                'payment': PaymentSerializer(payment).data,
                'order': payment.order.order_number
            }, status=status.HTTP_200_OK)
        else:
            # Mark payment as failed
            payment.mark_as_failed(
                error_message=result.get('error', 'Payment verification failed'),
                gateway_response=result.get('gateway_response', {})
            )
            
            return Response({
                'error': result.get('error', 'Payment verification failed'),
                'payment': PaymentSerializer(payment).data
            }, status=status.HTTP_400_BAD_REQUEST)


class PaymentCheckStatusAPIView(APIView):
    """
    API endpoint to check payment status and optionally trigger verification
    Useful when user paid but didn't return to callback_url
    """
    permission_classes = [IsAuthenticated]
    
    @swagger_auto_schema(
        operation_summary="Check payment status and verify if needed",
        operation_description="""
        Check the status of a payment and optionally verify it with the payment gateway.
        This is useful when the user paid but didn't return to the callback URL.
        
        **Authentication Required:** Yes (JWT token)
        
        **Query Parameters:**
        - `payment_id`: Payment ID to check (required)
        - `verify`: If 'true', will verify the payment with gateway (optional, default: false)
        
        **Response:**
        Returns current payment status, and if verify=true and payment is INITIATED,
        will verify with gateway and update status.
        """,
        manual_parameters=[
            openapi.Parameter(
                'payment_id',
                openapi.IN_QUERY,
                description="Payment ID to check",
                type=openapi.TYPE_STRING,
                required=True
            ),
            openapi.Parameter(
                'verify',
                openapi.IN_QUERY,
                description="If true, verify payment with gateway (for INITIATED payments only)",
                type=openapi.TYPE_BOOLEAN,
                required=False
            ),
        ],
        responses={
            200: openapi.Response(
                description="Payment status retrieved/verified",
                schema=PaymentSerializer
            ),
            404: "Payment not found",
            403: "Payment does not belong to user"
        }
    )
    def get(self, request):
        payment_id = request.query_params.get('payment_id')
        verify = request.query_params.get('verify', 'false').lower() == 'true'
        
        if not payment_id:
            return Response(
                {'error': 'payment_id parameter is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Get payment
        try:
            payment = Payment.objects.select_related('order').get(payment_id=payment_id)
        except Payment.DoesNotExist:
            return Response(
                {'error': 'Payment not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Check if payment belongs to authenticated user
        if payment.order.user != request.user:
            return Response(
                {'error': 'Payment does not belong to you'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # If verify is requested and payment is INITIATED, verify it
        if verify and payment.status == 'INITIATED':
            if not payment.authority:
                return Response({
                    'error': 'Payment does not have an authority code',
                    'payment': PaymentSerializer(payment).data
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Verify payment with Zarinpal
            gateway = get_zarinpal_gateway()
            result = gateway.verify_payment(
                authority=payment.authority,
                amount=payment.amount
            )
            
            if result['success']:
                # Mark payment as successful
                payment.mark_as_success(
                    ref_id=result['ref_id'],
                    gateway_response=result.get('gateway_response', {})
                )
                
                return Response({
                    'message': 'Payment verified successfully',
                    'payment': PaymentSerializer(payment).data,
                    'order': payment.order.order_number
                }, status=status.HTTP_200_OK)
            else:
                # Payment verification failed, but don't mark as failed yet
                # Return current status with verification result
                return Response({
                    'message': 'Payment verification attempted',
                    'verification_result': result.get('error', 'Verification failed'),
                    'payment': PaymentSerializer(payment).data,
                    'note': 'Payment is still in INITIATED status. It will be automatically checked by the system.'
                }, status=status.HTTP_200_OK)
        else:
            # Just return current status
            return Response({
                'payment': PaymentSerializer(payment).data,
                'order': payment.order.order_number if hasattr(payment.order, 'order_number') else None
            }, status=status.HTTP_200_OK)


class PaymentListAPIView(generics.ListAPIView):
    """
    API endpoint to list all payments for the authenticated user
    """
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """Return payments for orders belonging to the current user"""
        return Payment.objects.filter(
            order__user=self.request.user
        ).select_related('order').order_by('-created_at')
    
    @swagger_auto_schema(
        operation_summary="Get user's payment list",
        operation_description="List all payments for orders belonging to the authenticated user",
        responses={
            200: PaymentSerializer(many=True),
        }
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class PaymentDetailAPIView(generics.RetrieveAPIView):
    """
    API endpoint to retrieve a specific payment by ID
    """
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'payment_id'
    
    def get_queryset(self):
        """Return payments for orders belonging to the current user"""
        return Payment.objects.filter(
            order__user=self.request.user
        ).select_related('order')
    
    @swagger_auto_schema(
        operation_summary="Get payment details",
        operation_description="Retrieve details of a specific payment by payment_id",
        responses={
            200: PaymentSerializer,
            404: 'Payment not found'
        }
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

