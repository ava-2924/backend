# travel_project/urls.py
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.http import HttpResponse
from drf_yasg.views import get_schema_view
from drf_yasg import openapi
from rest_framework import permissions

# Simple favicon handler to prevent 404 errors
def favicon_view(request):
    return HttpResponse(status=204)  # No Content

# Determine Swagger base URL based on environment
swagger_url = None  # Let drf-yasg auto-detect

# Override for production to ensure HTTPS
if 'v2.tourbin.ai' in settings.ALLOWED_HOSTS:
    swagger_url = 'https://v2.tourbin.ai'
else:
    # For local development, always use localhost
    swagger_url = 'http://localhost:8000'

# Swagger schema view - simplified to avoid Wagtail conflicts
schema_view = get_schema_view(
    openapi.Info(
        title="Tour Marketplace API",
        default_version='v1',
        description="API for tour discovery, bookings, flights/hotels with SMS auth",
        terms_of_service="https://www.yourdomain.com/terms/",
        contact=openapi.Contact(email="api@tourmarket.com"),
        license=openapi.License(name="MIT License"),
    ),
    url=swagger_url if swagger_url else None,  # Only set if explicitly configured
    public=True,  # Allow unauth schema fetch
    permission_classes=(permissions.AllowAny,),  # Open for docs
)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('favicon.ico', favicon_view, name='favicon'),  # Handle favicon requests to prevent 404 errors
    path('api-auth/', include('rest_framework.urls')),  # Phase 2: SMS reg/login
    # path('api/locations/', include('locations.api.urls')),    
    path('api/transport/', include('transport.api.urls')),
    path('api/tour/', include('tour.api.urls')),
    path('api/provider/', include('provider.urls')),  # Provider URLs with hotel APIs
    # path('api/accommodations/', include('accommodations.urls')),  # Accommodations URLs for admin room types
    path('api/users/', include('users.api.urls')),
    path('api/order/', include('order.urls')),  # Order URLs for creating and managing orders
    path('api/payment/', include('payment.urls')),  # Payment URLs for Zarinpal integration
    # Swagger URLs
    path('', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
    path('redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),  # Alt: ReDoc UI
]

# Conditional: Only in dev
if settings.DEBUG:
    urlpatterns += [
        path('api/docs/', schema_view.with_ui('swagger', cache_timeout=0), name='api-docs'),  # Main docs endpoint
    ]
    # Serve media files during development
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)