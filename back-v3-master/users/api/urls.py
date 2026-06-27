# users/api/urls.py
from django.urls import path
from . import views, views_v2

app_name = 'users'

urlpatterns = [
    # === UNIFIED PHONE AUTHENTICATION (NEW - handles both registration and login) ===
    path('auth/phone/', views_v2.PhoneAuthView.as_view(), name='auth_phone'),

    # === PASSWORD LOGIN (for users who set a password) ===
    path('login/password/', views.PasswordLoginView.as_view(), name='login_password'),

    # === TOKEN REFRESH ===
    path('token/refresh/', views.RefreshTokenView.as_view(), name='refresh_token'),

    # === FORGOT PASSWORD ===
    path('password/reset/request/', views.RequestPasswordResetView.as_view(), name='request_password_reset'),
    path('password/reset/confirm/', views.ResetPasswordView.as_view(), name='reset_password'),

    # === PROFILE ===
    path('profile/', views.ProfileView.as_view(), name='profile'),
]