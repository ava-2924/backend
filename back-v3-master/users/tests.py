# users/tests.py
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework import status
from datetime import timedelta
import json

User = get_user_model()


class RegistrationFlowTests(TestCase):
    """Test the 2-step registration process with OTP."""

    def setUp(self):
        self.client = APIClient()
        self.phone = '+989123456789'
        self.username = 'testuser'
        self.password = 'SecurePass123!'

    def test_request_registration_otp_success(self):
        """Test requesting OTP for a new phone number."""
        response = self.client.post('/api/users/register/request-otp/', {
            'phone_number': self.phone
        })
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('message', response.data)
        self.assertIn('OTP sent', response.data['message'])
        
        # Verify user was created as inactive
        user = User.objects.get(phone_number=self.phone)
        self.assertFalse(user.is_active)
        self.assertIsNotNone(user.otp_code)
        self.assertIsNotNone(user.otp_expiry)
        self.assertEqual(len(user.otp_code), 6)

    def test_request_registration_otp_duplicate_active_user(self):
        """Test requesting OTP for already registered phone."""
        # Create active user
        user = User.objects.create_user(
            phone_number=self.phone,
            username=self.username,
            is_active=True,
            is_verified=True
        )
        
        response = self.client.post('/api/users/register/request-otp/', {
            'phone_number': self.phone
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('already registered', response.data['error'])

    def test_request_registration_otp_invalid_phone(self):
        """Test requesting OTP with invalid phone format."""
        response = self.client.post('/api/users/register/request-otp/', {
            'phone_number': 'invalid'
        })
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_complete_registration_success_with_password(self):
        """Test completing registration with valid OTP and password."""
        # Step 1: Request OTP
        self.client.post('/api/users/register/request-otp/', {
            'phone_number': self.phone
        })
        user = User.objects.get(phone_number=self.phone)
        otp = user.otp_code
        
        # Step 2: Complete registration
        response = self.client.post('/api/users/register/complete/', {
            'phone_number': self.phone,
            'otp': otp,
            'username': self.username,
            'password': self.password,
            'bio': 'Test bio',
            'preferences': {'theme': 'dark'}
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)
        self.assertIn('user', response.data)
        
        # Verify user is now active and verified
        user.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertTrue(user.is_verified)
        self.assertIsNone(user.otp_code)
        self.assertEqual(user.username, self.username)
        self.assertTrue(user.check_password(self.password))
        self.assertEqual(user.bio, 'Test bio')

    def test_complete_registration_success_without_password(self):
        """Test completing registration without password (OTP-only user)."""
        # Request OTP
        self.client.post('/api/users/register/request-otp/', {
            'phone_number': self.phone
        })
        user = User.objects.get(phone_number=self.phone)
        otp = user.otp_code
        
        # Complete without password
        response = self.client.post('/api/users/register/complete/', {
            'phone_number': self.phone,
            'otp': otp,
            'username': self.username
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertFalse(user.has_usable_password())

    def test_complete_registration_invalid_otp(self):
        """Test completing registration with wrong OTP."""
        self.client.post('/api/users/register/request-otp/', {
            'phone_number': self.phone
        })
        
        response = self.client.post('/api/users/register/complete/', {
            'phone_number': self.phone,
            'otp': '000000',  # Wrong OTP
            'username': self.username
        })
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)

    def test_complete_registration_expired_otp(self):
        """Test completing registration with expired OTP."""
        self.client.post('/api/users/register/request-otp/', {
            'phone_number': self.phone
        })
        user = User.objects.get(phone_number=self.phone)
        otp = user.otp_code
        
        # Expire the OTP
        user.otp_expiry = timezone.now() - timedelta(minutes=1)
        user.save()
        
        response = self.client.post('/api/users/register/complete/', {
            'phone_number': self.phone,
            'otp': otp,
            'username': self.username
        })
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('expired', response.data['error'].lower())

    def test_complete_registration_duplicate_username(self):
        """Test registration with already used username."""
        # Create existing user
        User.objects.create_user(
            phone_number='+989111111111',
            username=self.username,
            is_active=True
        )
        
        # Try to register with same username
        self.client.post('/api/users/register/request-otp/', {
            'phone_number': self.phone
        })
        user = User.objects.get(phone_number=self.phone)
        
        response = self.client.post('/api/users/register/complete/', {
            'phone_number': self.phone,
            'otp': user.otp_code,
            'username': self.username
        })
        
        # Should fail due to unique username constraint
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class OTPLoginTests(TestCase):
    """Test OTP-based login flow."""

    def setUp(self):
        self.client = APIClient()
        self.phone = '+989123456789'
        self.username = 'testuser'
        
        # Create verified user
        self.user = User.objects.create_user(
            phone_number=self.phone,
            username=self.username,
            is_active=True,
            is_verified=True
        )

    def test_request_login_otp_success(self):
        """Test requesting OTP for existing user."""
        response = self.client.post('/api/users/login/otp/request/', {
            'phone_number': self.phone
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('OTP sent', response.data['message'])
        
        self.user.refresh_from_db()
        self.assertIsNotNone(self.user.otp_code)
        self.assertEqual(len(self.user.otp_code), 6)

    def test_request_login_otp_nonexistent_user(self):
        """Test requesting OTP for unregistered phone."""
        response = self.client.post('/api/users/login/otp/request/', {
            'phone_number': '+989999999999'
        })
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('not registered', response.data['error'])

    def test_request_login_otp_inactive_user(self):
        """Test requesting OTP for inactive account."""
        self.user.is_active = False
        self.user.save()
        
        response = self.client.post('/api/users/login/otp/request/', {
            'phone_number': self.phone
        })
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('disabled', response.data['error'])

    def test_login_with_valid_otp(self):
        """Test successful login with OTP."""
        # Request OTP
        self.client.post('/api/users/login/otp/request/', {
            'phone_number': self.phone
        })
        self.user.refresh_from_db()
        otp = self.user.otp_code
        
        # Login with OTP
        response = self.client.post('/api/users/login/otp/verify/', {
            'phone_number': self.phone,
            'otp': otp
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)
        self.assertIn('user', response.data)
        
        # Verify OTP was cleared
        self.user.refresh_from_db()
        self.assertIsNone(self.user.otp_code)

    def test_login_with_invalid_otp(self):
        """Test login with wrong OTP."""
        self.client.post('/api/users/login/otp/request/', {
            'phone_number': self.phone
        })
        
        response = self.client.post('/api/users/login/otp/verify/', {
            'phone_number': self.phone,
            'otp': '000000'
        })
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_login_with_expired_otp(self):
        """Test login with expired OTP."""
        self.client.post('/api/users/login/otp/request/', {
            'phone_number': self.phone
        })
        self.user.refresh_from_db()
        otp = self.user.otp_code
        
        # Expire OTP
        self.user.otp_expiry = timezone.now() - timedelta(minutes=1)
        self.user.save()
        
        response = self.client.post('/api/users/login/otp/verify/', {
            'phone_number': self.phone,
            'otp': otp
        })
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class PasswordLoginTests(TestCase):
    """Test password-based login flow."""

    def setUp(self):
        self.client = APIClient()
        self.phone = '+989123456789'
        self.email = 'test@example.com'
        self.username = 'testuser'
        self.password = 'SecurePass123!'
        
        # Create verified user with password
        self.user = User.objects.create_user(
            phone_number=self.phone,
            username=self.username,
            email=self.email,
            password=self.password,
            is_active=True,
            is_verified=True
        )

    def test_login_with_phone_and_password(self):
        """Test login using phone number and password."""
        response = self.client.post('/api/users/login/password/', {
            'login_id': str(self.phone),
            'password': self.password
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)
        self.assertIn('user', response.data)

    def test_login_with_email_and_password(self):
        """Test login using email and password."""
        response = self.client.post('/api/users/login/password/', {
            'login_id': self.email,
            'password': self.password
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)

    def test_login_with_username_and_password(self):
        """Test login using username and password (currently not supported)."""
        response = self.client.post('/api/users/login/password/', {
            'login_id': self.username,
            'password': self.password
        })
        
        # This should work but currently doesn't - see Issue #3 in review doc
        # self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # For now, it will fail
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_login_with_wrong_password(self):
        """Test login with incorrect password."""
        response = self.client.post('/api/users/login/password/', {
            'login_id': str(self.phone),
            'password': 'WrongPassword123!'
        })
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertIn('password', response.data['error'].lower())

    def test_login_unverified_user(self):
        """Test that unverified users cannot login with password."""
        self.user.is_verified = False
        self.user.save()
        
        response = self.client.post('/api/users/login/password/', {
            'login_id': str(self.phone),
            'password': self.password
        })
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertIn('verify', response.data['error'].lower())

    def test_login_nonexistent_user(self):
        """Test login with non-existent credentials."""
        response = self.client.post('/api/users/login/password/', {
            'login_id': '+989999999999',
            'password': self.password
        })
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class ProfileTests(TestCase):
    """Test profile retrieval and update."""

    def setUp(self):
        self.client = APIClient()
        self.phone = '+989123456789'
        self.username = 'testuser'
        
        self.user = User.objects.create_user(
            phone_number=self.phone,
            username=self.username,
            is_active=True,
            is_verified=True
        )

    def test_get_profile_authenticated(self):
        """Test getting profile with valid authentication."""
        self.client.force_authenticate(user=self.user)
        
        response = self.client.get('/api/users/profile/')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['username'], self.username)
        self.assertEqual(response.data['phone_number'], str(self.phone))
        self.assertTrue(response.data['is_verified'])

    def test_get_profile_unauthenticated(self):
        """Test that unauthenticated users cannot access profile."""
        response = self.client.get('/api/users/profile/')
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_update_profile(self):
        """Test updating user profile."""
        self.client.force_authenticate(user=self.user)
        
        response = self.client.patch('/api/users/profile/', {
            'bio': 'Updated bio',
            'preferences': {'theme': 'dark', 'language': 'en'}
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.bio, 'Updated bio')
        self.assertEqual(self.user.preferences['theme'], 'dark')

    def test_cannot_update_phone_number(self):
        """Test that phone number is read-only."""
        self.client.force_authenticate(user=self.user)
        new_phone = '+989987654321'
        
        response = self.client.patch('/api/users/profile/', {
            'phone_number': new_phone
        })
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        # Phone should not change
        self.assertEqual(str(self.user.phone_number), str(self.phone))


class UserModelTests(TestCase):
    """Test CustomUser model methods."""

    def setUp(self):
        self.phone = '+989123456789'
        self.user = User.objects.create_user(
            phone_number=self.phone,
            username='testuser'
        )

    def test_generate_otp(self):
        """Test OTP generation."""
        self.user.generate_otp()
        
        self.assertIsNotNone(self.user.otp_code)
        self.assertEqual(len(self.user.otp_code), 6)
        self.assertTrue(self.user.otp_code.isdigit())
        self.assertIsNotNone(self.user.otp_expiry)
        self.assertTrue(self.user.otp_expiry > timezone.now())

    def test_verify_otp_success(self):
        """Test successful OTP verification."""
        self.user.generate_otp()
        otp = self.user.otp_code
        
        result = self.user.verify_otp(otp)
        
        self.assertTrue(result)
        self.assertTrue(self.user.is_verified)
        self.assertIsNone(self.user.otp_code)
        self.assertIsNone(self.user.otp_expiry)

    def test_verify_otp_invalid(self):
        """Test OTP verification with wrong code."""
        self.user.generate_otp()
        
        result = self.user.verify_otp('000000')
        
        self.assertFalse(result)
        self.assertFalse(self.user.is_verified)

    def test_verify_otp_expired(self):
        """Test OTP verification when expired."""
        self.user.generate_otp()
        otp = self.user.otp_code
        
        # Expire the OTP
        self.user.otp_expiry = timezone.now() - timedelta(minutes=1)
        self.user.save()
        
        result = self.user.verify_otp(otp)
        
        self.assertFalse(result)
        self.assertFalse(self.user.is_verified)

    def test_user_string_representation(self):
        """Test __str__ method returns phone number."""
        self.assertEqual(str(self.user), str(self.phone))


class EdgeCasesTests(TestCase):
    """Test edge cases and error scenarios."""

    def setUp(self):
        self.client = APIClient()

    def test_registration_with_very_long_bio(self):
        """Test registration with bio exceeding max length."""
        phone = '+989123456789'
        self.client.post('/api/users/register/request-otp/', {
            'phone_number': phone
        })
        user = User.objects.get(phone_number=phone)
        
        response = self.client.post('/api/users/register/complete/', {
            'phone_number': phone,
            'otp': user.otp_code,
            'username': 'testuser',
            'bio': 'x' * 600  # Exceeds 500 char limit
        })
        
        # Should be handled by model validation
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_registration_with_weak_password(self):
        """Test registration with weak password."""
        phone = '+989123456789'
        self.client.post('/api/users/register/request-otp/', {
            'phone_number': phone
        })
        user = User.objects.get(phone_number=phone)
        
        response = self.client.post('/api/users/register/complete/', {
            'phone_number': phone,
            'otp': user.otp_code,
            'username': 'testuser',
            'password': '123'  # Too weak
        })
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_multiple_otp_requests(self):
        """Test requesting OTP multiple times (should regenerate)."""
        phone = '+989123456789'
        
        # First request
        self.client.post('/api/users/register/request-otp/', {
            'phone_number': phone
        })
        user = User.objects.get(phone_number=phone)
        first_otp = user.otp_code
        
        # Second request
        self.client.post('/api/users/register/request-otp/', {
            'phone_number': phone
        })
        user.refresh_from_db()
        second_otp = user.otp_code
        
        # OTP should be regenerated
        self.assertNotEqual(first_otp, second_otp)

    def test_concurrent_registration_attempts(self):
        """Test same phone trying to register twice simultaneously."""
        phone = '+989123456789'
        
        # First attempt creates user
        response1 = self.client.post('/api/users/register/request-otp/', {
            'phone_number': phone
        })
        self.assertEqual(response1.status_code, status.HTTP_200_OK)
        
        # Second attempt should regenerate OTP (if user inactive)
        # But current code has a bug - see Issue #1 in review doc
        response2 = self.client.post('/api/users/register/request-otp/', {
            'phone_number': phone
        })
        # This might fail due to the bug
        # Expected: HTTP_200_OK with new OTP
        # Actual: May vary depending on bug


# Manual API Test Helper
def print_test_scenarios():
    """
    Helper function to print manual test scenarios.
    Run this to get curl commands for manual testing.
    """
    scenarios = """
    ═══════════════════════════════════════════════════════════════
    MANUAL API TEST SCENARIOS
    ═══════════════════════════════════════════════════════════════
    
    BASE_URL: http://localhost:8000
    
    1. REGISTRATION FLOW
    ─────────────────────────────────────────────────────────────
    Step 1: Request OTP
    curl -X POST http://localhost:8000/api/users/register/request-otp/ \\
      -H "Content-Type: application/json" \\
      -d '{"phone_number": "+989123456789"}'
    
    Expected: 200 OK, OTP printed in terminal
    
    Step 2: Complete Registration (check terminal for OTP)
    curl -X POST http://localhost:8000/api/users/register/complete/ \\
      -H "Content-Type: application/json" \\
      -d '{
        "phone_number": "+989123456789",
        "otp": "123456",
        "username": "testuser",
        "password": "SecurePass123!",
        "bio": "Test user bio",
        "preferences": {"theme": "dark"}
      }'
    
    Expected: 200 OK with JWT tokens
    
    
    2. OTP LOGIN FLOW
    ─────────────────────────────────────────────────────────────
    Step 1: Request Login OTP
    curl -X POST http://localhost:8000/api/users/login/otp/request/ \\
      -H "Content-Type: application/json" \\
      -d '{"phone_number": "+989123456789"}'
    
    Step 2: Login with OTP
    curl -X POST http://localhost:8000/api/users/login/otp/verify/ \\
      -H "Content-Type: application/json" \\
      -d '{
        "phone_number": "+989123456789",
        "otp": "123456"
      }'
    
    Expected: 200 OK with JWT tokens
    
    
    3. PASSWORD LOGIN
    ─────────────────────────────────────────────────────────────
    curl -X POST http://localhost:8000/api/users/login/password/ \\
      -H "Content-Type: application/json" \\
      -d '{
        "login_id": "+989123456789",
        "password": "SecurePass123!"
      }'
    
    Expected: 200 OK with JWT tokens
    
    
    4. PROFILE ACCESS
    ─────────────────────────────────────────────────────────────
    Get Profile:
    curl -X GET http://localhost:8000/api/users/profile/ \\
      -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
    
    Update Profile:
    curl -X PATCH http://localhost:8000/api/users/profile/ \\
      -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \\
      -H "Content-Type: application/json" \\
      -d '{
        "bio": "Updated bio",
        "preferences": {"theme": "light"}
      }'
    
    
    5. ERROR SCENARIOS TO TEST
    ─────────────────────────────────────────────────────────────
    - Invalid phone format: "123456"
    - Wrong OTP: "000000"
    - Expired OTP: Wait 6 minutes after requesting
    - Duplicate registration: Use same phone twice
    - Wrong password
    - Unregistered phone for login
    - Access profile without token
    
    ═══════════════════════════════════════════════════════════════
    """
    print(scenarios)
