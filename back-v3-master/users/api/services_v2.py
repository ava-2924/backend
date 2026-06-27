# users/api/services_v2.py
"""
Unified authentication services - handles both registration and login.
"""
import logging
from django.utils import timezone
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.tokens import RefreshToken
from sms.services import send_sms
from django.conf import settings

logger = logging.getLogger(__name__)

User = get_user_model()


def request_phone_otp(phone_number: str):
    """
    Request OTP for phone number.
    Creates user if doesn't exist, or reuses existing user.
    
    Returns:
        dict: {
            'user': User instance,
            'is_new_user': bool,
            'otp_created_at': datetime,
            'otp_expires_at': datetime,
            'otp_code': str (only in DEBUG mode)
        }
    """
    # Check if user exists
    try:
        user = User.objects.get(phone_number=phone_number)
        is_new_user = False
        
        # If user is already active and verified, just send login OTP
        if user.is_active and user.is_verified:
            pass  # Will send OTP below
        # If user is inactive, they're in registration process
        elif not user.is_active:
            pass  # Will send OTP below
            
    except User.DoesNotExist:
        # Create new user (inactive, unverified)
        import re
        phone_digits = re.sub(r'\D', '', str(phone_number))
        user = User.objects.create(
            phone_number=phone_number,
            username=f'user_{phone_digits}',
            is_active=False,
            is_verified=False
        )
        user.set_unusable_password()
        user.save()
        is_new_user = True
    
    # Generate OTP
    otp_created_at = timezone.now()
    user.generate_otp()
    # No need to refresh_from_db - generate_otp() already saves and updates otp_expiry
    
    # Send SMS asynchronously (non-blocking)
    # Directly call send_sms instead of nested task to reduce overhead
    message = f'Your Tour Marketplace OTP: {user.otp_code}. Expires in 2 min. Reply STOP to opt-out.'
    try:
        send_sms.delay(str(user.phone_number), message, 'OTP Verification')
    except Exception as e:
        # Log error but don't block the response if Celery is unavailable
        logger.warning(f"Failed to queue SMS task: {e}")
    
    result = {
        'user': user,
        'is_new_user': is_new_user,
        'otp_created_at': otp_created_at,
        'otp_expires_at': user.otp_expiry,
    }
    
    # Add OTP code in DEBUG mode (for development only)
    if settings.DEBUG:
        result['otp_code'] = user.otp_code
    
    return result


def verify_phone_otp(phone_number: str, otp: str):
    """
    Verify OTP and authenticate user.
    If new user, activates and verifies them.
    
    Returns:
        dict: {
            'user': User instance,
            'is_new_user': bool,
            'access': str (JWT access token),
            'refresh': str (JWT refresh token)
        }
    """
    try:
        user = User.objects.get(phone_number=phone_number)
    except User.DoesNotExist:
        raise ValueError('Phone number not found. Please request OTP first.')
    
    # Verify OTP
    if not user.verify_otp(otp):
        raise ValueError('Invalid or expired OTP.')
    
    # Check if this is a new user (first time verification)
    is_new_user = not user.is_active
    
    # Activate user if not already active
    if not user.is_active:
        user.is_active = True
        user.save()
    
    # Generate JWT tokens
    refresh = RefreshToken.for_user(user)
    
    # Send welcome/login SMS asynchronously (non-blocking)
    # This is a notification, so it shouldn't block the response
    if is_new_user:
        message = f'Welcome! Your account is ready. Complete your profile to get started.'
        subject = 'Registration Success'
    else:
        message = f'Login successful at {timezone.now().strftime("%H:%M")}.'
        subject = 'Login Alert'
    
    # Send SMS asynchronously (non-blocking)
    try:
        send_sms.delay(str(user.phone_number), message, subject)
    except Exception as e:
        # Log error but don't block the response if Celery is unavailable
        logger.warning(f"Failed to queue SMS task: {e}")
    
    return {
        'user': user,
        'is_new_user': is_new_user,
        'access': str(refresh.access_token),
        'refresh': str(refresh),
    }

