# users/services.py
from django.utils import timezone
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.tokens import RefreshToken
from celery import shared_task
from sms.services import send_sms
import logging

logger = logging.getLogger(__name__)

User = get_user_model()


@shared_task(bind=True)
def send_otp_sms(self, user_id: int, otp: str):
    try:
        user = User.objects.get(id=user_id)
        message = f'Your Tour Marketplace OTP: {otp}. Expires in 5 min. Reply STOP to opt-out.'
        send_sms.delay(str(user.phone_number), message, 'OTP Verification')
    except User.DoesNotExist:
        # Don't retry if user doesn't exist - this is a permanent error
        logger.error(f"User with id={user_id} does not exist. Cannot send OTP.")
        # Task fails gracefully without retrying
        return


# === REGISTRATION ===
def send_registration_otp(phone_number: str):
    if User.objects.filter(phone_number=phone_number).exists():
        user = User.objects.get(phone_number=phone_number)
        if user.is_active:
            raise ValueError('Phone already registered.')
        # Allow resend if inactive - reuse existing user
    else:
        user = User.objects.create(
            phone_number=phone_number,
            username=f'temp_{phone_number}',
            is_active=False
        )
    # Regenerate OTP for both new and existing inactive users
    user.generate_otp()
    send_otp_sms.delay(user.id, user.otp_code)
    return user


def complete_registration(phone_number: str, otp: str):
    try:
        # Query by phone only, let verify_otp handle OTP validation
        user = User.objects.get(phone_number=phone_number)
        if not user.verify_otp(otp):
            raise ValueError('Invalid or expired OTP.')

        # Auto-generate username from phone number (e.g., user_989123456789)
        import re
        phone_digits = re.sub(r'\D', '', str(phone_number))  # Remove non-digits
        user.username = f'user_{phone_digits}'
        
        user.is_active = True
        # No password set - user can only login via OTP
        user.set_unusable_password()
        user.save()

        welcome = f'Welcome! Your account is ready. Complete your profile to get started.'
        send_sms.delay(str(user.phone_number), welcome, 'Registration Success')
        return user
    except User.DoesNotExist:
        raise ValueError('Invalid phone or OTP.')


# === OTP LOGIN ===
def send_login_otp(phone_number: str):
    try:
        user = User.objects.get(phone_number=phone_number)
        if not user.is_active:
            raise ValueError('Account is disabled.')
        user.generate_otp()
        send_otp_sms.delay(user.id, user.otp_code)
        return user
    except User.DoesNotExist:
        raise ValueError('Phone not registered.')


def login_with_otp(phone_number: str, otp: str):
    try:
        user = User.objects.get(phone_number=phone_number)
        if user.verify_otp(otp):
            refresh = RefreshToken.for_user(user)
            login_msg = f'OTP login at {timezone.now().strftime("%H:%M")}.'
            send_sms.delay(str(user.phone_number), login_msg, 'Login Alert')
            return {
                'refresh': str(refresh),
                'access': str(refresh.access_token),
                'user': user
            }
        raise ValueError('Invalid or expired OTP.')
    except User.DoesNotExist:
        raise ValueError('User not found.')


# === PASSWORD LOGIN ===
def password_login(login_id: str, password: str):
    from django.db.models import Q
    try:
        # Support username, phone_number, or email
        user = User.objects.get(
            Q(phone_number=login_id) | Q(email=login_id) | Q(username=login_id)
        )
    except User.DoesNotExist:
        raise ValueError('Invalid credentials.')

    if not user.check_password(password):
        raise ValueError('Invalid password.')

    if not user.is_verified:
        raise ValueError('Please verify your phone first.')

    refresh = RefreshToken.for_user(user)
    login_msg = f'Password login at {timezone.now().strftime("%H:%M")}.'
    send_sms.delay(str(user.phone_number), login_msg, 'Login Alert')

    return {
        'refresh': str(refresh),
        'access': str(refresh.access_token),
        'user': user
    }


# === FORGOT PASSWORD ===
def request_password_reset(phone_number: str):
    """
    Request password reset OTP.
    Sends OTP to user's phone for password reset.
    """
    try:
        user = User.objects.get(phone_number=phone_number)
        if not user.is_active:
            raise ValueError('Account is disabled.')
        if not user.is_verified:
            raise ValueError('Phone number is not verified. Please verify your phone first.')
        
        # Check if user has a password set
        if not user.has_usable_password():
            raise ValueError('No password set for this account. You can only login via OTP.')
        
        # Generate and send OTP
        user.generate_otp()
        send_otp_sms.delay(user.id, user.otp_code)
        return user
    except User.DoesNotExist:
        raise ValueError('Phone number not found.')


def reset_password(phone_number: str, otp: str, new_password: str):
    """
    Reset password using OTP verification.
    Verifies OTP and sets new password.
    """
    try:
        user = User.objects.get(phone_number=phone_number)
        if not user.is_active:
            raise ValueError('Account is disabled.')
        
        # Verify OTP
        if not user.verify_otp(otp):
            raise ValueError('Invalid or expired OTP.')
        
        # Set new password
        user.set_password(new_password)
        user.save()
        
        # Send confirmation SMS
        reset_msg = f'Your password has been reset successfully at {timezone.now().strftime("%H:%M")}.'
        send_sms.delay(str(user.phone_number), reset_msg, 'Password Reset')
        
        return user
    except User.DoesNotExist:
        raise ValueError('Phone number not found.')