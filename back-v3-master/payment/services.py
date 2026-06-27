"""
Zarinpal Payment Gateway Service
Uses Zarinpal sandbox for testing

Based on official Zarinpal API documentation:
https://next.zarinpal.com/paymentGateway/guide/

Important Notes:
- Amounts are stored in Toman (IRR/10) in the database
- Zarinpal API requires amounts in Rials (IRR), so we convert by multiplying by 10
- Mobile and email are sent in a metadata object
- Payment URLs follow the format: https://www.zarinpal.com/pg/StartPay/{authority} (production)
  or https://sandbox.zarinpal.com/pg/StartPay/{authority}?gateway=ZarinGate (sandbox)
"""
import requests
import logging
import uuid
import json
from django.conf import settings
from decimal import Decimal

logger = logging.getLogger(__name__)


def is_valid_authority(authority, allow_mock_format=False):
    """
    Validate Zarinpal authority format
    Authority must be:
    - Exactly 36 characters
    - Start with 'A' or 'S' (Zarinpal uses both prefixes)
    - Contain at least some non-zero characters (not all zeros)
    - If allow_mock_format=False, reject mock-style authorities (A + many zeros + 4 hex)
    """
    if not authority:
        return False
    if len(authority) != 36:
        return False
    if not (authority.startswith('A') or authority.startswith('S')):
        return False
    # Check if it's all zeros after prefix (invalid)
    if authority[1:].strip('0') == '':
        return False
    
    # If not allowing mock format, check if it looks like a mock authority
    # Mock authorities typically have pattern: A + 31 zeros + 4 hex characters
    if not allow_mock_format and authority.startswith('A'):
        # Check if it matches mock pattern (A + mostly zeros + short hex at end)
        non_zero_chars = authority[1:].strip('0')
        # If there are very few non-zero characters (like 4 hex chars at the end), it's likely mock
        if len(non_zero_chars) <= 4 and len(non_zero_chars) > 0:
            # Check if the non-zero part is at the end (mock pattern)
            if authority[-len(non_zero_chars):] == non_zero_chars:
                return False
    
    return True


class ZarinpalPaymentGateway:
    """
    Zarinpal payment gateway integration
    Supports both sandbox and production modes
    Also supports mock mode for local testing when Zarinpal is not accessible
    """
    
    # Zarinpal API endpoints
    SANDBOX_BASE_URL = "https://sandbox.zarinpal.com/pg/v4/payment"
    PRODUCTION_BASE_URL = "https://api.zarinpal.com/pg/v4/payment"
    
    def __init__(self):
        self.merchant_id = getattr(settings, 'ZARINPAL_MERCHANT_ID', '')
        self.sandbox_mode = getattr(settings, 'ZARINPAL_SANDBOX', True)
        self.mock_mode = getattr(settings, 'ZARINPAL_MOCK', False)
        self.base_url = self.SANDBOX_BASE_URL if self.sandbox_mode else self.PRODUCTION_BASE_URL
        
        if not self.merchant_id and not self.mock_mode:
            logger.warning("ZARINPAL_MERCHANT_ID is not set in settings. Enable ZARINPAL_MOCK=True for testing.")
        
        if self.mock_mode:
            logger.info("Zarinpal is running in MOCK mode - no real API calls will be made")
        else:
            # Log configuration for debugging (mask merchant ID for security)
            masked_merchant_id = f"{self.merchant_id[:8]}...{self.merchant_id[-4:]}" if len(self.merchant_id) > 12 else "***"
            logger.info(f"Zarinpal configured: Mode={'SANDBOX' if self.sandbox_mode else 'PRODUCTION'}, Merchant ID: {masked_merchant_id}")
    
    def _get_request_url(self, endpoint):
        """Get full URL for API endpoint"""
        return f"{self.base_url}/{endpoint}"
    
    def initiate_payment(self, amount, description, callback_url, mobile=None, email=None):
        """
        Initiate a payment request with Zarinpal
        
        Args:
            amount: Amount in Toman (IRR / 10) - will be converted to Rials for Zarinpal API
            description: Payment description
            callback_url: URL to redirect after payment
            mobile: Customer mobile number (optional)
            email: Customer email (optional)
        
        Returns:
            dict: {
                'success': bool,
                'authority': str (if success),
                'payment_url': str (if success),
                'error': str (if failed)
            }
        """
        # Convert amount from Toman to Rials (Zarinpal API expects amount in Rials)
        # 1 Toman = 10 Rials
        amount_toman = Decimal(str(amount))
        amount_rials = int(amount_toman * 10)
        
        if amount_rials < 10000:  # Minimum 10000 Rials (1000 Toman)
            return {
                'success': False,
                'error': 'Minimum payment amount is 1000 Toman (10000 Rials)'
            }
        
        # Mock mode for testing
        if self.mock_mode:
            # Generate exactly 36 character authority (A + 35 characters)
            mock_hex = uuid.uuid4().hex[:4].upper()
            authority = f"A{'0' * 31}{mock_hex}"  # A + 31 zeros + 4 hex = 36 total
            
            # Generate proper Zarinpal payment URL format (even in mock mode)
            # Production: https://www.zarinpal.com/pg/StartPay/{authority}
            # Sandbox: https://sandbox.zarinpal.com/pg/StartPay/{authority}
            if self.sandbox_mode:
                payment_url = f"https://sandbox.zarinpal.com/pg/StartPay/{authority}?gateway=ZarinGate"
            else:
                payment_url = f"https://www.zarinpal.com/pg/StartPay/{authority}"
            
            logger.info(f"[MOCK] Payment initiated successfully. Authority: {authority} (length: {len(authority)})")
            logger.info(f"[MOCK] Payment URL: {payment_url}")
            logger.warning("[MOCK] In mock mode, payment URL is for testing only. No real payment will be processed.")
            
            return {
                'success': True,
                'authority': authority,
                'payment_url': payment_url,
                'gateway_response': {
                    'data': {
                        'code': 100,
                        'message': 'Success (Mock Mode)',
                        'authority': authority
                    }
                }
            }
        
        # Real Zarinpal API call
        if not self.merchant_id:
            return {
                'success': False,
                'error': 'Zarinpal merchant ID is not configured. Set ZARINPAL_MERCHANT_ID or enable ZARINPAL_MOCK=True for testing.'
            }
        
        # Prepare request data according to Zarinpal API documentation
        # https://next.zarinpal.com/paymentGateway/guide/
        data = {
            "merchant_id": self.merchant_id,
            "amount": amount_rials,  # Amount in Rials (not Toman)
            "description": description,
            "callback_url": callback_url,
        }
        
        # Add optional metadata fields (mobile and email should be in metadata object)
        metadata = {}
        if mobile:
            metadata["mobile"] = mobile
        if email:
            metadata["email"] = email
        
        if metadata:
            data["metadata"] = metadata
        
        try:
            # Make request to Zarinpal
            response = requests.post(
                self._get_request_url("request.json"),
                json=data,
                headers={'Content-Type': 'application/json'},
                timeout=10
            )
            
            # Check if response has content before parsing JSON
            if not response.text or not response.text.strip():
                logger.error(f"Empty response from Zarinpal API. Status code: {response.status_code}")
                return {
                    'success': False,
                    'error': f'Network error: Empty response from payment gateway (HTTP {response.status_code})',
                    'error_type': 'empty_response',
                    'http_status': response.status_code
                }
            
            # Handle specific HTTP status codes
            if response.status_code == 403:
                # HTTP 403 usually means authentication/authorization issue
                masked_merchant_id = f"{self.merchant_id[:8]}...{self.merchant_id[-4:]}" if len(self.merchant_id) > 12 else "***"
                logger.error(f"HTTP 403 Forbidden from Zarinpal API. Mode: {'SANDBOX' if self.sandbox_mode else 'PRODUCTION'}, Merchant ID: {masked_merchant_id}")
                logger.error(f"Response content: {response.text[:500]}")
                
                # Try to parse JSON if possible
                try:
                    response_data = response.json()
                    error_message = response_data.get('errors', {}).get('message', 'Access forbidden')
                except (json.JSONDecodeError, ValueError):
                    error_message = 'Access forbidden - Invalid merchant ID or account not authorized'
                
                # Provide specific suggestions based on mode
                if self.sandbox_mode:
                    suggestion = 'For SANDBOX testing, use merchant ID: 00000000-0000-0000-0000-000000000000. Verify your merchant ID matches your Zarinpal sandbox account.'
                else:
                    suggestion = 'Verify your production merchant ID is correct and your Zarinpal account is fully activated and verified.'
                
                return {
                    'success': False,
                    'error': f'Zarinpal authentication error (HTTP 403): {error_message}. Please check your ZARINPAL_MERCHANT_ID configuration.',
                    'error_type': 'authentication_error',
                    'http_status': 403,
                    'suggestion': suggestion,
                    'mode': 'SANDBOX' if self.sandbox_mode else 'PRODUCTION',
                    'response_preview': response.text[:500] if response.text else 'Empty response'
                }
            
            # Try to parse JSON response
            try:
                response_data = response.json()
            except (json.JSONDecodeError, ValueError) as json_error:
                logger.error(f"Invalid JSON response from Zarinpal API. Status: {response.status_code}, Content: {response.text[:200]}")
                return {
                    'success': False,
                    'error': f'Network error: Invalid response from payment gateway (HTTP {response.status_code}). Response is not valid JSON.',
                    'error_type': 'invalid_json',
                    'http_status': response.status_code,
                    'response_preview': response.text[:200] if response.text else 'Empty response'
                }
            
            # Check response
            if response.status_code == 200 and response_data.get('data', {}).get('code') == 100:
                authority = response_data['data']['authority']
                
                # Ensure authority is exactly 36 characters (Zarinpal requirement)
                if len(authority) != 36:
                    if len(authority) > 36:
                        authority = authority[:36]
                        logger.warning(f"Authority was {len(response_data['data']['authority'])} characters, truncated to 36: {authority}")
                    else:
                        # Pad with zeros if shorter (shouldn't happen, but handle it)
                        authority = authority.ljust(36, '0')
                        logger.warning(f"Authority was {len(response_data['data']['authority'])} characters, padded to 36: {authority}")
                
                # Build payment URL according to Zarinpal documentation
                # Production: https://www.zarinpal.com/pg/StartPay/{authority}
                # Sandbox: https://sandbox.zarinpal.com/pg/StartPay/{authority}
                if self.sandbox_mode:
                    payment_url = f"https://sandbox.zarinpal.com/pg/StartPay/{authority}?gateway=ZarinGate"
                else:
                    payment_url = f"https://www.zarinpal.com/pg/StartPay/{authority}"
                
                logger.info(f"Payment initiated successfully. Authority: {authority} (length: {len(authority)})")
                
                return {
                    'success': True,
                    'authority': authority,
                    'payment_url': payment_url,
                    'gateway_response': response_data
                }
            else:
                error_code = response_data.get('errors', {}).get('code', 'Unknown')
                error_message = response_data.get('errors', {}).get('message', 'Payment initiation failed')
                
                logger.error(f"Payment initiation failed. Code: {error_code}, Message: {error_message}")
                
                return {
                    'success': False,
                    'error': f"Zarinpal error {error_code}: {error_message}",
                    'error_code': error_code,
                    'gateway_response': response_data
                }
        
        except requests.exceptions.RequestException as e:
            error_msg = str(e)
            
            # Check if it's a DNS resolution error
            if 'Failed to resolve' in error_msg or 'NameResolutionError' in error_msg or 'Temporary failure in name resolution' in error_msg:
                logger.error(f"DNS resolution error: Cannot reach Zarinpal API. Enable mock mode for testing.")
                return {
                    'success': False,
                    'error': f'Network error: Cannot reach Zarinpal API ({error_msg}). Please check your internet connection or enable ZARINPAL_MOCK=True in settings for local testing.',
                    'error_type': 'network_error',
                    'suggestion': 'Set ZARINPAL_MOCK=True in your .env file to enable mock mode for local testing'
                }
            
            logger.error(f"Network error during payment initiation: {error_msg}")
            return {
                'success': False,
                'error': f'Network error: {error_msg}'
            }
        except Exception as e:
            logger.error(f"Unexpected error during payment initiation: {str(e)}")
            return {
                'success': False,
                'error': f'Unexpected error: {str(e)}'
            }
    
    def verify_payment(self, authority, amount):
        """
        Verify a payment with Zarinpal
        
        Args:
            authority: Authority code from payment initiation
            amount: Original payment amount in Toman (will be converted to Rials)
        
        Returns:
            dict: {
                'success': bool,
                'ref_id': str (if success),
                'error': str (if failed)
            }
        """
        # Ensure authority is exactly 36 characters (Zarinpal requirement)
        original_authority = authority
        if len(authority) != 36:
            if len(authority) > 36:
                authority = authority[:36]
                logger.warning(f"Authority was {len(original_authority)} characters, truncated to 36: {authority}")
            else:
                # Pad with zeros if shorter (shouldn't happen, but handle it)
                authority = authority.ljust(36, '0')
                logger.warning(f"Authority was {len(original_authority)} characters, padded to 36: {authority}")
        
        # Convert amount from Toman to Rials (Zarinpal API expects amount in Rials)
        # 1 Toman = 10 Rials
        amount_toman = Decimal(str(amount))
        amount_rials = int(amount_toman * 10)
        
        # Mock mode for testing
        if self.mock_mode:
            ref_id = str(uuid.uuid4().int % 1000000000)  # Generate a random ref_id
            
            logger.info(f"[MOCK] Payment verified successfully. RefID: {ref_id}, Authority: {authority}")
            
            return {
                'success': True,
                'ref_id': ref_id,
                'gateway_response': {
                    'data': {
                        'code': 100,
                        'message': 'Success (Mock Mode)',
                        'ref_id': int(ref_id)
                    }
                }
            }
        
        # Real Zarinpal API call
        if not self.merchant_id:
            return {
                'success': False,
                'error': 'Zarinpal merchant ID is not configured. Set ZARINPAL_MERCHANT_ID or enable ZARINPAL_MOCK=True for testing.'
            }
        
        # Prepare request data according to Zarinpal API documentation
        # https://next.zarinpal.com/paymentGateway/guide/
        data = {
            "merchant_id": self.merchant_id,
            "amount": amount_rials,  # Amount in Rials (not Toman)
            "authority": authority
        }
        
        try:
            # Make request to Zarinpal
            response = requests.post(
                self._get_request_url("verify.json"),
                json=data,
                headers={'Content-Type': 'application/json'},
                timeout=10
            )
            
            # Check if response has content before parsing JSON
            if not response.text or not response.text.strip():
                logger.error(f"Empty response from Zarinpal API. Status code: {response.status_code}")
                return {
                    'success': False,
                    'error': f'Network error: Empty response from payment gateway (HTTP {response.status_code})',
                    'error_type': 'empty_response',
                    'http_status': response.status_code
                }
            
            # Handle specific HTTP status codes
            if response.status_code == 403:
                # HTTP 403 usually means authentication/authorization issue
                masked_merchant_id = f"{self.merchant_id[:8]}...{self.merchant_id[-4:]}" if len(self.merchant_id) > 12 else "***"
                logger.error(f"HTTP 403 Forbidden from Zarinpal API. Mode: {'SANDBOX' if self.sandbox_mode else 'PRODUCTION'}, Merchant ID: {masked_merchant_id}")
                logger.error(f"Response content: {response.text[:500]}")
                
                # Try to parse JSON if possible
                try:
                    response_data = response.json()
                    error_message = response_data.get('errors', {}).get('message', 'Access forbidden')
                except (json.JSONDecodeError, ValueError):
                    error_message = 'Access forbidden - Invalid merchant ID or account not authorized'
                
                # Provide specific suggestions based on mode
                if self.sandbox_mode:
                    suggestion = 'For SANDBOX testing, use merchant ID: 00000000-0000-0000-0000-000000000000. Verify your merchant ID matches your Zarinpal sandbox account.'
                else:
                    suggestion = 'Verify your production merchant ID is correct and your Zarinpal account is fully activated and verified.'
                
                return {
                    'success': False,
                    'error': f'Zarinpal authentication error (HTTP 403): {error_message}. Please check your ZARINPAL_MERCHANT_ID configuration.',
                    'error_type': 'authentication_error',
                    'http_status': 403,
                    'suggestion': suggestion,
                    'mode': 'SANDBOX' if self.sandbox_mode else 'PRODUCTION',
                    'response_preview': response.text[:500] if response.text else 'Empty response'
                }
            
            # Try to parse JSON response
            try:
                response_data = response.json()
            except (json.JSONDecodeError, ValueError) as json_error:
                logger.error(f"Invalid JSON response from Zarinpal API. Status: {response.status_code}, Content: {response.text[:200]}")
                return {
                    'success': False,
                    'error': f'Network error: Invalid response from payment gateway (HTTP {response.status_code}). Response is not valid JSON.',
                    'error_type': 'invalid_json',
                    'http_status': response.status_code,
                    'response_preview': response.text[:200] if response.text else 'Empty response'
                }
            
            # Check response
            if response.status_code == 200:
                code = response_data.get('data', {}).get('code', -1)
                
                if code == 100:  # Success
                    ref_id = response_data['data']['ref_id']
                    
                    logger.info(f"Payment verified successfully. RefID: {ref_id}, Authority: {authority}")
                    
                    return {
                        'success': True,
                        'ref_id': str(ref_id),
                        'gateway_response': response_data
                    }
                elif code == 101:  # Already verified
                    ref_id = response_data.get('data', {}).get('ref_id', '')
                    
                    logger.warning(f"Payment already verified. RefID: {ref_id}, Authority: {authority}")
                    
                    return {
                        'success': True,
                        'ref_id': str(ref_id) if ref_id else None,
                        'already_verified': True,
                        'gateway_response': response_data
                    }
                else:
                    error_code = response_data.get('errors', {}).get('code', code)
                    error_message = response_data.get('errors', {}).get('message', 'Payment verification failed')
                    
                    logger.error(f"Payment verification failed. Code: {error_code}, Message: {error_message}")
                    
                    return {
                        'success': False,
                        'error': f"Zarinpal error {error_code}: {error_message}",
                        'error_code': error_code,
                        'gateway_response': response_data
                    }
            else:
                error_message = response_data.get('errors', {}).get('message', 'Payment verification failed')
                
                logger.error(f"Payment verification failed. Status: {response.status_code}, Message: {error_message}")
                
                return {
                    'success': False,
                    'error': f"HTTP {response.status_code}: {error_message}",
                    'gateway_response': response_data
                }
        
        except requests.exceptions.RequestException as e:
            error_msg = str(e)
            
            # Check if it's a DNS resolution error
            if 'Failed to resolve' in error_msg or 'NameResolutionError' in error_msg or 'Temporary failure in name resolution' in error_msg:
                logger.error(f"DNS resolution error: Cannot reach Zarinpal API. Enable mock mode for testing.")
                return {
                    'success': False,
                    'error': f'Network error: Cannot reach Zarinpal API ({error_msg}). Please check your internet connection or enable ZARINPAL_MOCK=True in settings for local testing.',
                    'error_type': 'network_error',
                    'suggestion': 'Set ZARINPAL_MOCK=True in your .env file to enable mock mode for local testing'
                }
            
            logger.error(f"Network error during payment verification: {error_msg}")
            return {
                'success': False,
                'error': f'Network error: {error_msg}'
            }
        except Exception as e:
            logger.error(f"Unexpected error during payment verification: {str(e)}")
            return {
                'success': False,
                'error': f'Unexpected error: {str(e)}'
            }


# Singleton instance
_zarinpal_gateway = None


def get_zarinpal_gateway():
    """Get Zarinpal gateway instance (singleton)"""
    global _zarinpal_gateway
    if _zarinpal_gateway is None:
        _zarinpal_gateway = ZarinpalPaymentGateway()
    return _zarinpal_gateway

