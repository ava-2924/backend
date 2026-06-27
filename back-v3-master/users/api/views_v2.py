# users/api/views_v2.py
"""
Unified authentication views - single endpoint for registration and login.
"""
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

from . import serializers_v2
from .serializers import ProfileSerializer
from . import services_v2


class PhoneAuthView(APIView):
    """
    Unified phone authentication endpoint.
    
    Handles both registration and login in a single flow:
    1. Send phone_number only -> Request OTP
    2. Send phone_number + otp -> Verify and authenticate
    
    No need to know if user is new or existing - the system handles it automatically.
    """
    permission_classes = [AllowAny]

    @swagger_auto_schema(
        request_body=serializers_v2.PhoneAuthSerializer,
        responses={
            200: openapi.Response(
                description="Success",
                examples={
                    "application/json": {
                        "step1_request_otp": {
                            "message": "OTP sent to your phone",
                            "is_new_user": True,
                            "otp_created_at": "2025-11-02T07:00:00Z",
                            "otp_expires_at": "2025-11-02T07:02:00Z",
                            "otp_code": "123456"
                        },
                        "step2_verify_otp": {
                            "message": "Authentication successful",
                            "is_new_user": True,
                            "access": "eyJ0eXAiOiJKV1QiLCJhbGc...",
                            "refresh": "eyJ0eXAiOiJKV1QiLCJhbGc...",
                            "user": {
                                "id": 1,
                                "phone_number": "+989123456789",
                                "username": "user_989123456789",
                                "bio": "",
                                "profile_image": None,
                                "preferences": {},
                                "is_verified": True
                            }
                        }
                    }
                }
            ),
            400: "Bad Request - Invalid data or OTP"
        },
        operation_description="""
        **Unified Phone Authentication Endpoint**
        
        This single endpoint handles both registration and login automatically.
        
        **Step 1: Request OTP**
        Send only phone_number:
        ```json
        {
          "phone_number": "+989123456789"
        }
        ```
        
        Response:
        ```json
        {
          "message": "OTP sent to your phone",
          "is_new_user": true,
          "otp_created_at": "2025-11-02T07:00:00Z",
          "otp_expires_at": "2025-11-02T07:02:00Z",
          "otp_code": "123456"  // Only in DEBUG mode
        }
        ```
        
        **Step 2: Verify OTP**
        Send phone_number + otp:
        ```json
        {
          "phone_number": "+989123456789",
          "otp": "123456"
        }
        ```
        
        Response:
        ```json
        {
          "message": "Authentication successful",
          "is_new_user": true,
          "access": "eyJ0eXAiOi...",
          "refresh": "eyJ0eXAiOi...",
          "user": {
            "id": 1,
            "phone_number": "+989123456789",
            "username": "user_989123456789",
            ...
          }
        }
        ```
        
        **Notes:**
        - OTP is valid for 2 minutes
        - `is_new_user` indicates if this is first-time authentication
        - `otp_code` is only returned in DEBUG mode for development
        - Works for both new users (registration) and existing users (login)
        """
    )
    def post(self, request):
        serializer = serializers_v2.PhoneAuthSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        phone_number = serializer.validated_data['phone_number']
        otp = serializer.validated_data.get('otp')
        
        try:
            if not otp:
                # Step 1: Request OTP
                result = services_v2.request_phone_otp(phone_number)
                
                response_data = {
                    'message': 'OTP sent to your phone',
                    'is_new_user': result['is_new_user'],
                    'otp_created_at': result['otp_created_at'].isoformat(),
                    'otp_expires_at': result['otp_expires_at'].isoformat(),
                }
                
                # Add OTP code in DEBUG mode
                if 'otp_code' in result:
                    response_data['otp_code'] = result['otp_code']
                
                return Response(response_data, status=status.HTTP_200_OK)
            
            else:
                # Step 2: Verify OTP and authenticate
                result = services_v2.verify_phone_otp(phone_number, otp)
                
                return Response({
                    'message': 'Authentication successful',
                    'is_new_user': result['is_new_user'],
                    'access': result['access'],
                    'refresh': result['refresh'],
                    'user': ProfileSerializer(result['user']).data
                }, status=status.HTTP_200_OK)
                
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response(
                {'error': 'An error occurred. Please try again.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

