# Quick Start: Production Setup Guide

This guide provides immediate code changes needed for production deployment.

## 1. Update requirements_dev.txt

Add these packages:

```txt
gunicorn==21.2.0
django-redis==5.4.0
sentry-sdk==1.40.0
whitenoise==6.6.0
django-prometheus==2.3.1
psycopg[binary,pool]==3.2.0
```

## 2. Update settings.py - Add Production Configurations

Add these sections to `tourbin/settings.py`:

```python
# Add after existing imports
import sentry_sdk
from sentry_sdk.integrations.django import DjangoIntegration
from sentry_sdk.integrations.celery import CeleryIntegration
from sentry_sdk.integrations.logging import LoggingIntegration

# ... existing code ...

# Sentry Configuration (add after SECRET_KEY)
if not DEBUG:
    sentry_sdk.init(
        dsn=env('SENTRY_DSN', default=''),
        integrations=[
            DjangoIntegration(transaction_style='url'),
            CeleryIntegration(monitor_beat_tasks=True),
            LoggingIntegration(level=logging.INFO, event_level=logging.ERROR),
        ],
        traces_sample_rate=0.1,
        send_default_pii=False,
        environment=env('ENVIRONMENT', default='production'),
    )

# ... existing code ...

# Redis Caching Configuration (add after CELERY configuration)
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': env(
            'REDIS_CACHE_URL',
            default=f"redis://:{env('REDIS_PASSWORD', default='')}@{env('REDIS_HOST', default='web-redis')}:6379/1"
        ),
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'COMPRESSOR': 'django_redis.compressors.zlib.ZlibCompressor',
            'IGNORE_EXCEPTIONS': True,
        },
        'KEY_PREFIX': 'tourbin',
        'TIMEOUT': 300,
    }
}

# Session Configuration with Cache Backend
SESSION_ENGINE = 'django.contrib.sessions.backends.cache'
SESSION_CACHE_ALIAS = 'default'

# ... existing MIDDLEWARE ...

# Update MIDDLEWARE to include WhiteNoise and Prometheus
MIDDLEWARE = [
    'django_prometheus.middleware.PrometheusBeforeMiddleware',  # Add this first
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',  # Add this after SecurityMiddleware
    'corsheaders.middleware.CorsMiddleware',
    # ... rest of existing middleware ...
    'django_prometheus.middleware.PrometheusAfterMiddleware',  # Add this last
]

# ... existing INSTALLED_APPS ...

# Add to INSTALLED_APPS
INSTALLED_APPS = [
    # ... existing apps ...
    'django_prometheus',  # Add this
]

# Security Settings (add after ALLOWED_HOSTS)
if not DEBUG:
    SECURE_SSL_REDIRECT = env.bool('SECURE_SSL_REDIRECT', default=True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = env.int('SECURE_HSTS_SECONDS', default=31536000)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_BROWSER_XSS_FILTER = True
    X_FRAME_OPTIONS = 'DENY'

# WhiteNoise Configuration (add after MEDIA_ROOT)
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

# Database Connection Pooling (update existing DATABASES section)
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': env('DATABASE_NAME'),
        'USER': env('DATABASE_USER'),
        'PASSWORD': env('DATABASE_PASSWORD'),
        'HOST': env('DATABASE_HOST'),
        'PORT': env('DATABASE_PORT', default='5432'),
        'OPTIONS': {
            'client_encoding': 'UTF8',
            'connect_timeout': 10,
            # Connection pooling (requires psycopg[binary,pool])
            'pool': {
                'min_size': 5,
                'max_size': 20,
                'timeout': 30,
            },
        },
        'CONN_MAX_AGE': 0,  # Must be 0 when using pooling
    },
}

# Update Logging Configuration
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
        'json': {
            'format': '{"level": "{levelname}", "time": "{asctime}", "module": "{module}", "process": {process:d}, "message": "{message}"}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'json' if not DEBUG else 'verbose',
        },
        'file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': '/var/log/django/debug.log',
            'maxBytes': 1024 * 1024 * 100,  # 100 MB
            'backupCount': 5,
            'formatter': 'verbose',
        },
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': 'INFO' if not DEBUG else 'DEBUG',
            'propagate': False,
        },
        'tourbin': {  # Your app logger
            'handlers': ['console'],
            'level': 'INFO' if not DEBUG else 'DEBUG',
            'propagate': False,
        },
        'accommodations': {
            'handlers': ['console'],
            'level': 'INFO' if not DEBUG else 'DEBUG',
            'propagate': False,
        },
    },
}
```

## 3. Create Health Check Endpoint

Create `core/views.py` (or update if exists):

```python
from django.http import JsonResponse
from django.db import connection
from django.core.cache import cache
from django.views.decorators.http import require_http_methods

@require_http_methods(["GET"])
def health_check(request):
    """
    Health check endpoint for load balancer and monitoring.
    Returns 200 if healthy, 503 if unhealthy.
    """
    checks = {
        'status': 'healthy',
        'database': 'unknown',
        'cache': 'unknown',
    }
    
    # Check database
    try:
        connection.ensure_connection()
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        checks['database'] = 'connected'
    except Exception as e:
        checks['database'] = f'error: {str(e)}'
        checks['status'] = 'unhealthy'
    
    # Check cache
    try:
        test_key = 'health_check_test'
        cache.set(test_key, 'ok', 10)
        if cache.get(test_key) == 'ok':
            checks['cache'] = 'connected'
        cache.delete(test_key)
    except Exception as e:
        checks['cache'] = f'error: {str(e)}'
        checks['status'] = 'unhealthy'
    
    status_code = 200 if checks['status'] == 'healthy' else 503
    return JsonResponse(checks, status=status_code)
```

Update `core/urls.py` (create if doesn't exist):

```python
from django.urls import path
from . import views

urlpatterns = [
    path('health/', views.health_check, name='health'),
]
```

Update `tourbin/urls.py`:

```python
# Add this import
from core.views import health_check

urlpatterns = [
    path('health/', health_check, name='health'),  # Add this
    path('metrics/', include('django_prometheus.urls')),  # Add Prometheus metrics
    # ... rest of existing URLs ...
]
```

## 4. Update docker-compose.yml

Replace the `web-backend` service command:

```yaml
web-backend:
  # ... existing config ...
  command: >
    sh -c "python manage.py collectstatic --noinput &&
           python manage.py migrate &&
           gunicorn tourbin.wsgi:application 
             --bind 0.0.0.0:8000 
             --workers 4 
             --threads 2 
             --timeout 120 
             --max-requests 1000 
             --max-requests-jitter 50 
             --access-logfile - 
             --error-logfile - 
             --log-level info"
  # ... rest of config ...
```

For better performance with async support, use Uvicorn instead:

```yaml
command: >
  sh -c "python manage.py collectstatic --noinput &&
         python manage.py migrate &&
         uvicorn tourbin.asgi:application 
           --host 0.0.0.0 
           --port 8000 
           --workers 4 
           --loop uvloop 
           --log-level info"
```

## 5. Update nginx/default.conf

Replace the entire file with optimized configuration:

```nginx
# Worker processes
worker_processes auto;
worker_connections 1024;

# Gzip compression
gzip on;
gzip_vary on;
gzip_min_length 1000;
gzip_types text/plain text/css application/json application/javascript text/xml application/xml application/xml+rss text/javascript;

# Buffer sizes
client_body_buffer_size 128k;
client_max_body_size 20M;
client_header_buffer_size 1k;
large_client_header_buffers 4 16k;

# Timeouts
client_body_timeout 12;
client_header_timeout 12;
keepalive_timeout 65;
send_timeout 10;

# Rate limiting
limit_req_zone $binary_remote_addr zone=api_limit:10m rate=10r/s;

server {
    listen 80;
    server_name localhost;

    client_max_body_size 20M;

    # Let's Encrypt ACME challenge
    location /.well-known/acme-challenge/ {
        root /var/www/certbot;
    }

    # Health check endpoint (no rate limiting)
    location /health/ {
        proxy_pass http://web-backend:8000;
        proxy_set_header Host $host;
        access_log off;
    }

    # Metrics endpoint (restrict access)
    location /metrics/ {
        allow 127.0.0.1;
        allow 10.0.0.0/8;  # Internal network
        deny all;
        proxy_pass http://web-backend:8000;
        proxy_set_header Host $host;
    }

    # API endpoints with rate limiting
    location /api/ {
        limit_req zone=api_limit burst=20 nodelay;
        proxy_pass http://web-backend:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Timeouts
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
        
        # Buffering
        proxy_buffering on;
        proxy_buffer_size 4k;
        proxy_buffers 8 4k;
        proxy_busy_buffers_size 8k;
    }

    # All other requests
    location / {
        proxy_pass http://web-backend:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Timeouts
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }

    # Static files
    location /static/ {
        alias /staticfiles/;
        expires 30d;
        add_header Cache-Control "public, immutable";
        access_log off;
    }

    location /staticfiles/ {
        alias /staticfiles/;
        expires 30d;
        add_header Cache-Control "public, immutable";
        access_log off;
    }

    # Media files
    location /media/ {
        alias /media/;
        expires 7d;
        add_header Cache-Control "public";
        access_log off;
    }

    error_page 500 502 503 504 /50x.html;
    location = /50x.html {
        root /usr/share/nginx/html;
    }
}
```

## 6. Update .env.prod template

Add these new environment variables to `env.prod.template`:

```bash
# ... existing variables ...

# Environment
ENVIRONMENT=production

# Sentry DSN (get from sentry.io)
SENTRY_DSN=

# Redis Cache URL (separate from Celery Redis)
REDIS_CACHE_URL=redis://:YOUR_REDIS_PASSWORD@web-redis:6379/1

# Security Settings
SECURE_SSL_REDIRECT=True
SECURE_HSTS_SECONDS=31536000

# CORS Settings (set to False and specify origins)
CORS_ALLOW_ALL_ORIGINS=False
CORS_ALLOWED_ORIGINS=https://v2.tourbin.ai,https://www.tourbin.ai
```

## 7. Update Dockerfile (optional optimization)

Add health check and optimize:

```dockerfile
# Build Stage
FROM python:3.10-slim AS builder

WORKDIR /app

# Install required dependencies for PostgreSQL
RUN apt-get update && apt-get install -y \
    gcc libpq-dev && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

# Copy requirements and install dependencies in a wheel format
COPY requirements_dev.txt .
RUN pip wheel --disable-pip-version-check --no-cache-dir --no-deps --wheel-dir /app/wheels -r requirements_dev.txt

# Final Stage
FROM python:3.10-slim

WORKDIR /app

# Install PostgreSQL dependencies
RUN apt-get update && apt-get install -y libpq-dev && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

# Create log directory
RUN mkdir -p /var/log/django

# Copy Python dependencies
COPY --from=builder /app/wheels /wheels
COPY --from=builder /app/requirements_dev.txt .
RUN pip install --disable-pip-version-check --no-cache-dir /wheels/*

# Copy project files to the container
COPY . .

# Expose port for the app
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD python -c "import requests; requests.get('http://localhost:8000/health/')" || exit 1

# CMD is omitted, as it is defined in docker-compose
```

## 8. Add Docker Compose Health Checks

Update `docker-compose.yml` to add health checks:

```yaml
web-backend:
  # ... existing config ...
  healthcheck:
    test: ["CMD", "python", "-c", "import requests; requests.get('http://localhost:8000/health/')"]
    interval: 30s
    timeout: 10s
    retries: 3
    start_period: 40s
  # ... rest of config ...
```

## 9. Testing Checklist

Before deploying to production:

- [ ] Test health endpoint: `curl http://localhost:8001/health/`
- [ ] Test metrics endpoint: `curl http://localhost:8001/metrics/`
- [ ] Verify static files are served correctly
- [ ] Verify caching is working (check Redis)
- [ ] Load test with Locust or similar (target: 500 req/sec)
- [ ] Verify all environment variables are set correctly
- [ ] Test database connection pooling
- [ ] Verify Sentry error tracking (intentionally trigger an error)
- [ ] Check logs are formatted correctly (JSON in production)
- [ ] Verify security headers are present

## 10. Load Testing Example

Create `loadtest.py` using Locust:

```python
from locust import HttpUser, task, between

class TourbinUser(HttpUser):
    wait_time = between(1, 3)
    
    @task(3)
    def view_home(self):
        self.client.get("/")
    
    @task(2)
    def view_api_docs(self):
        self.client.get("/")
    
    @task(1)
    def health_check(self):
        self.client.get("/health/")
```

Run: `locust -f loadtest.py --host=http://localhost:8001 --users 100 --spawn-rate 10`

## Next Steps

1. Review the full `DEPLOYMENT_CHECKLIST.md` for complete requirements
2. Set up monitoring stack (Prometheus + Grafana)
3. Configure CI/CD pipeline
4. Set up automated backups
5. Document runbook procedures


