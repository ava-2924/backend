# users/api/serializers.py
from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password
from phonenumber_field.serializerfields import PhoneNumberField as PhoneSerializerField
from ..models import CustomUser


class RequestOTPRegistrationSerializer(serializers.Serializer):
    phone_number = PhoneSerializerField(
        help_text="Phone number in E.164 format (e.g., +1234567890)"
    )

    class Meta:
        ref_name = "RequestOTPRegistrationInput"


class CompleteRegistrationSerializer(serializers.Serializer):
    phone_number = PhoneSerializerField(
        help_text="Phone number used to request OTP"
    )
    otp = serializers.CharField(
        max_length=6,
        min_length=6,
        help_text="6-digit OTP received on phone"
    )

    class Meta:
        ref_name = "CompleteRegistrationInput"


class RequestOTPLoginSerializer(serializers.Serializer):
    phone_number = PhoneSerializerField(
        help_text="Phone number to receive login OTP"
    )

    class Meta:
        ref_name = "RequestOTPLoginInput"


class OTPLoginSerializer(serializers.Serializer):
    phone_number = PhoneSerializerField(
        help_text="Phone number used for OTP"
    )
    otp = serializers.CharField(
        max_length=6,
        min_length=6,
        help_text="6-digit login OTP"
    )

    class Meta:
        ref_name = "OTPLoginInput"


class PasswordLoginSerializer(serializers.Serializer):
    login_id = serializers.CharField(
        help_text="Username, phone number, or email"
    )
    password = serializers.CharField(
        write_only=True,
        help_text="Account password"
    )

    class Meta:
        ref_name = "PasswordLoginInput"


class RequestPasswordResetSerializer(serializers.Serializer):
    """Serializer for requesting password reset OTP"""
    phone_number = PhoneSerializerField(
        help_text="Phone number associated with the account"
    )

    class Meta:
        ref_name = "RequestPasswordResetInput"


class ResetPasswordSerializer(serializers.Serializer):
    """Serializer for resetting password with OTP"""
    phone_number = PhoneSerializerField(
        help_text="Phone number used to request password reset"
    )
    otp = serializers.CharField(
        max_length=6,
        min_length=6,
        help_text="6-digit OTP received on phone"
    )
    new_password = serializers.CharField(
        write_only=True,
        validators=[validate_password],
        help_text="New password (min 8 chars, not too common)"
    )

    class Meta:
        ref_name = "ResetPasswordInput"


class RefreshTokenSerializer(serializers.Serializer):
    """Serializer for refreshing access token"""
    refresh = serializers.CharField(
        help_text="JWT refresh token obtained during login"
    )

    class Meta:
        ref_name = "RefreshTokenInput"


class ProfileSerializer(serializers.ModelSerializer):
    phone_number = serializers.CharField(
        read_only=True,
        help_text="Verified phone number"
    )
    password = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        validators=[validate_password],
        help_text="New password (optional, min 8 chars, not too common). Use to set/change password."
    )

    class Meta:
        model = CustomUser
        fields = (
            'id',
            'phone_number',
            'username',
            'bio',
            'profile_image',
            'preferences',
            'is_verified',
            'password'
        )
        read_only_fields = ('id', 'phone_number', 'is_verified')
        ref_name = "UserProfileOutput"
    
    def update(self, instance, validated_data):
        """Update user profile, handle password separately."""
        # Extract password if provided
        password = validated_data.pop('password', None)
        
        # Update other fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        
        # Set password if provided
        if password:
            instance.set_password(password)
        
        instance.save()
        return instance