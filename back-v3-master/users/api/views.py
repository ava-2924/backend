# users/api/views.py
"""
User views - Profile and Password Login only.
Phone authentication has been moved to views_v2.py (unified endpoint).
"""
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError

from .. import services
from ..selectors import user_profile
from . import serializers


# === PASSWORD LOGIN ===
class PasswordLoginView(APIView):
    """Login using username/phone/email + password."""
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        request_body=serializers.PasswordLoginSerializer,
        responses={200: serializers.ProfileSerializer},
        operation_description="Login using username, phone, or email + password."
    )
    def post(self, request):
        serializer = serializers.PasswordLoginSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=400)
        try:
            tokens = services.password_login(
                serializer.validated_data['login_id'],
                serializer.validated_data['password']
            )
            return Response({
                'refresh': tokens['refresh'],
                'access': tokens['access'],
                'user': serializers.ProfileSerializer(tokens['user']).data
            })
        except ValueError as e:
            return Response({'error': str(e)}, status=401)


# === FORGOT PASSWORD ===
class RequestPasswordResetView(APIView):
    """Request password reset OTP."""
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        request_body=serializers.RequestPasswordResetSerializer,
        responses={
            200: openapi.Response(
                description="OTP sent successfully",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'message': openapi.Schema(type=openapi.TYPE_STRING),
                        'phone_number': openapi.Schema(type=openapi.TYPE_STRING)
                    }
                )
            ),
            400: openapi.Response(description="Bad Request"),
            401: openapi.Response(description="Unauthorized")
        },
        operation_description="""
        Request a password reset OTP.
        
        Sends a 6-digit OTP to the user's verified phone number.
        The OTP expires in 2 minutes.
        
        **Requirements:**
        - Phone number must be registered and verified
        - Account must be active
        - User must have a password set (cannot reset if only using OTP login)
        """
    )
    def post(self, request):
        serializer = serializers.RequestPasswordResetSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=400)
        
        try:
            user = services.request_password_reset(
                serializer.validated_data['phone_number']
            )
            return Response({
                'message': 'Password reset OTP has been sent to your phone.',
                'phone_number': str(user.phone_number)
            }, status=200)
        except ValueError as e:
            return Response({'error': str(e)}, status=400)


class ResetPasswordView(APIView):
    """Reset password using OTP verification."""
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        request_body=serializers.ResetPasswordSerializer,
        responses={
            200: openapi.Response(
                description="Password reset successfully",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'message': openapi.Schema(
                            type=openapi.TYPE_STRING,
                            description="Success message"
                        ),
                        'user': openapi.Schema(
                            type=openapi.TYPE_OBJECT,
                            description="User profile data",
                            properties={
                                'id': openapi.Schema(type=openapi.TYPE_INTEGER),
                                'phone_number': openapi.Schema(type=openapi.TYPE_STRING),
                                'username': openapi.Schema(type=openapi.TYPE_STRING),
                                'bio': openapi.Schema(type=openapi.TYPE_STRING, allow_null=True),
                                'profile_image': openapi.Schema(type=openapi.TYPE_STRING, allow_null=True),
                                'preferences': openapi.Schema(type=openapi.TYPE_OBJECT),
                                'is_verified': openapi.Schema(type=openapi.TYPE_BOOLEAN)
                            }
                        )
                    }
                ),
                examples={
                    "application/json": {
                        "message": "Password has been reset successfully. You can now login with your new password.",
                        "user": {
                            "id": 1,
                            "phone_number": "+1234567890",
                            "username": "user_1234567890",
                            "bio": "",
                            "is_verified": True
                        }
                    }
                }
            ),
            400: openapi.Response(description="Bad Request"),
            401: openapi.Response(description="Unauthorized")
        },
        operation_description="""
        Reset password using OTP verification.
        
        Verifies the OTP sent to the user's phone and sets a new password.
        
        **Requirements:**
        - Valid OTP (must be requested within last 2 minutes)
        - New password must meet security requirements (min 8 chars, not too common)
        
        **Note:** After successful reset, you can login with the new password.
        """
    )
    def post(self, request):
        serializer = serializers.ResetPasswordSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=400)
        
        try:
            user = services.reset_password(
                phone_number=serializer.validated_data['phone_number'],
                otp=serializer.validated_data['otp'],
                new_password=serializer.validated_data['new_password']
            )
            return Response({
                'message': 'Password has been reset successfully. You can now login with your new password.',
                'user': serializers.ProfileSerializer(user).data
            }, status=200)
        except ValueError as e:
            return Response({'error': str(e)}, status=400)


# === TOKEN REFRESH ===
class RefreshTokenView(APIView):
    """Refresh access token using refresh token."""
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        request_body=serializers.RefreshTokenSerializer,
        responses={
            200: openapi.Response(
                description="Token refreshed successfully",
                schema=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'access': openapi.Schema(
                            type=openapi.TYPE_STRING,
                            description="New JWT access token"
                        ),
                        'refresh': openapi.Schema(
                            type=openapi.TYPE_STRING,
                            description="New JWT refresh token (if rotation enabled)"
                        )
                    }
                ),
                examples={
                    "application/json": {
                        "access": "eyJ0eXAiOiJKV1QiLCJhbGc...",
                        "refresh": "eyJ0eXAiOiJKV1QiLCJhbGc..."  # Only if ROTATE_REFRESH_TOKENS is True
                    }
                }
            ),
            400: openapi.Response(description="Bad Request - Invalid refresh token"),
            401: openapi.Response(description="Unauthorized - Token expired or invalid")
        },
        operation_description="""
        Refresh access token using a valid refresh token.
        
        **When to use:**
        - When your access token has expired (default: 45 minutes)
        - Before making authenticated API requests with an expired access token
        
        **Request:**
        ```json
        {
          "refresh": "eyJ0eXAiOiJKV1QiLCJhbGc..."
        }
        ```
        
        **Response:**
        ```json
        {
          "access": "eyJ0eXAiOiJKV1QiLCJhbGc..."
        }
        ```
        
        **Notes:**
        - Refresh token expires after 1 day (default)
        - If token rotation is enabled, a new refresh token will also be returned
        - Store the new access token and use it for subsequent API requests
        - Include the access token in the Authorization header: `Bearer <access_token>`
        """
    )
    def post(self, request):
        serializer = serializers.RefreshTokenSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            refresh_token = RefreshToken(serializer.validated_data['refresh'])
            
            # Get access token (refresh token stays the same until expiration)
            access_token = refresh_token.access_token
            
            # Return only new access token - refresh token remains unchanged
            response_data = {
                'access': str(access_token)
            }
            
            # Note: With ROTATE_REFRESH_TOKENS=False, the refresh token stays the same
            # until it expires (1 day). Client should continue using the same refresh token.
            
            return Response(response_data, status=status.HTTP_200_OK)
            
        except TokenError as e:
            return Response(
                {'error': 'Invalid or expired refresh token', 'detail': str(e)},
                status=status.HTTP_401_UNAUTHORIZED
            )
        except Exception as e:
            return Response(
                {'error': 'An error occurred while refreshing token', 'detail': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


# === PROFILE ===
class ProfileView(APIView):
    """Get and update user profile."""
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        responses={200: serializers.ProfileSerializer},
        operation_description="Get current user's profile."
    )
    def get(self, request):
        user = user_profile(request.user.id)
        serializer = serializers.ProfileSerializer(user)
        return Response(serializer.data)

    @swagger_auto_schema(
        request_body=serializers.ProfileSerializer,
        responses={200: serializers.ProfileSerializer},
        operation_description="""
        Update current user's profile (partial update allowed).
        
        You can update:
        - username
        - bio
        - profile_image
        - preferences
        - password (set or change password)
        
        Note: 
        - phone_number and is_verified are read-only
        - password is write-only (won't be returned in response)
        - All fields are optional (send only what you want to update)
        
        Example to set/change password:
        ```json
        {
          "password": "MyNewSecurePass123!"
        }
        ```
        
        Example to update bio and set password:
        ```json
        {
          "bio": "Travel enthusiast",
          "password": "SecurePass123!"
        }
        ```
        """
    )
    def patch(self, request):
        user = user_profile(request.user.id)
        serializer = serializers.ProfileSerializer(user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=400)

