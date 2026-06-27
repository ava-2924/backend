# users/api/serializers_v2.py
"""
Unified authentication serializers - simpler, cleaner API design.
"""
from rest_framework import serializers
from phonenumber_field.serializerfields import PhoneNumberField as PhoneSerializerField
from phonenumber_field.phonenumber import PhoneNumber


class IranianPhoneNumberField(PhoneSerializerField):
    """
    Custom phone number field that accepts Iranian phone numbers in local format (0992...)
    and normalizes them to E.164 format (+98992...).
    """
    
    def to_internal_value(self, data):
        """
        Convert phone number to E.164 format.
        Accepts:
        - E.164 format: +989921234567
        - Local format: 09921234567 (starts with 09)
        """
        if isinstance(data, PhoneNumber):
            return data
        
        # Convert to string and remove any whitespace
        phone_str = str(data).strip()
        
        # If already in E.164 format, use parent validation
        if phone_str.startswith('+'):
            return super().to_internal_value(phone_str)
        
        # Handle local Iranian format (starts with 09)
        # Examples: 09921234567, 09121234567, etc.
        if phone_str.startswith('09') and len(phone_str) == 11:
            # Remove leading 0 and add +98
            normalized = '+98' + phone_str[1:]
            return super().to_internal_value(normalized)
        
        # If it doesn't match expected formats, try parent validation
        # This will raise appropriate validation errors
        return super().to_internal_value(phone_str)


class PhoneAuthSerializer(serializers.Serializer):
    """
    Unified serializer for phone-based authentication.
    
    Step 1 (Request OTP): Send only phone_number
    Step 2 (Verify OTP): Send phone_number + otp
    
    Phone number can be in:
    - E.164 format: +989921234567
    - Local Iranian format: 09921234567 (starts with 09)
    """
    phone_number = IranianPhoneNumberField(
        help_text="Phone number in E.164 format (e.g., +989921234567) or local format (e.g., 09921234567)"
    )
    otp = serializers.CharField(
        max_length=6,
        min_length=6,
        required=False,
        allow_blank=True,
        help_text="6-digit OTP code (required only for verification step)"
    )

    class Meta:
        ref_name = "PhoneAuthInput"

