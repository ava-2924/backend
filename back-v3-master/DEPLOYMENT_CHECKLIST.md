# Django Production Deployment Checklist - 500 Users/Second

This comprehensive checklist covers all actions required to make the Tourbin Django project production-ready and capable of handling ~500 requests per second.

---

## 🔴 CRITICAL - Production Readiness (Must Do Before Launch)

### 1. Replace Development Server with Production WSGI Server

**Current Issue:** Using `runserver` which is NOT production-ready (single-threaded, no worker processes).

**Action Required:**
- [ ] Install Gunicorn: Add `gunicorn==21.2.0` to `requirements_dev.txt`
- [ ] Replace `runserver` command in `docker-compose.yml` with Gunicorn
- [ ] Configure appropriate number of workers: `gunicorn --workers 4 --threads 2 --bind 0.0.0.0:8000 tourbin.wsgi:application`
- [ ] For async support, consider Uvicorn: `uvicorn tourbin.asgi:application --host 0.0.0.0 --port 8000 --workers 4`

**Recommended Worker Calculation:**
- Formula: `(2 × CPU cores) + 1`
- For 500 req/sec: Start with 8-16 workers (can scale horizontally)
- Add `--timeout 120` for long-running requests
- Add `--max-requests 1000` and `--max-requests-jitter 50` for worker recycling

### 2. Security Hardening

- [ ] **Set `DEBUG = False`** in production `.env.prod`
- [ ] **Generate strong `SECRET_KEY`**: Use `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`
- [ ] **Set secure CORS origins**: Change `CORS_ALLOW_ALL_ORIGINS=False` and set specific `CORS_ALLOWED_ORIGINS`
- [ ] **Enable HTTPS-only settings:**
  ```python
  SECURE_SSL_REDIRECT = True
  SESSION_COOKIE_SECURE = True
  CSRF_COOKIE_SECURE = True
  SECURE_HSTS_SECONDS = 31536000
  SECURE_HSTS_INCLUDE_SUBDOMAINS = True
  SECURE_HSTS_PRELOAD = True
  SECURE_CONTENT_TYPE_NOSNIFF = True
  SECURE_BROWSER_XSS_FILTER = True
  X_FRAME_OPTIONS = 'DENY'
  ```
- [ ] **Hide sensitive headers**: Add `SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')` (already present)
- [ ] **Database credentials**: Ensure strong passwords in production
- [ ] **Redis password**: Ensure strong `REDIS_PASSWORD` in production

### 3. Database Configuration & Connection Pooling

**Current Issue:** Basic connection settings, no pooling for high concurrency.

**Actions Required:**
- [ ] **Install connection pooler**: Add `psycopg[binary,pool]` or use PgBouncer
- [ ] **Configure database connection pooling in settings.py:**
  ```python
  DATABASES = {
      'default': {
          # ... existing config ...
          'CONN_MAX_AGE': 0,  # Disable persistent connections when using pool
          'OPTIONS': {
              'client_encoding': 'UTF8',
              'connect_timeout': 10,
              'pool': {  # Connection pool configuration
                  'min_size': 5,
                  'max_size': 20,
                  'timeout': 30,
              }
          }
      }
  }
  ```
- [ ] **OR use PgBouncer** (recommended for high concurrency):
  - Add PgBouncer service to `docker-compose.yml`
  - Point Django to PgBouncer (port 6432) instead of PostgreSQL directly
  - Configure pool mode: `transaction` or `session`
- [ ] **Database indexes**: Review and add indexes for frequently queried fields
- [ ] **Database query optimization**: Use `django-debug-toolbar` in dev to identify slow queries
- [ ] **Enable query logging in production** for analysis:
  ```python
  LOGGING['loggers']['django.db.backends'] = {
      'level': 'WARNING',  # Set to 'DEBUG' temporarily for query analysis
      'handlers': ['console'],
  }
  ```

### 4. Redis Caching Configuration

**Current Issue:** No caching configured, Redis only used for Celery.

**Actions Required:**
- [ ] **Configure Redis cache backend in settings.py:**
  ```python
  CACHES = {
      'default': {
          'BACKEND': 'django.core.cache.backends.redis.RedisCache',
          'LOCATION': env('REDIS_CACHE_URL', default='redis://:REDIS_PASSWORD@web-redis:6379/1'),
          'OPTIONS': {
              'CLIENT_CLASS': 'django_redis.client.DefaultClient',
              'PARSER_CLASS': 'redis.connection.HiredisParser',
              'CONNECTION_POOL_KWARGS': {
                  'max_connections': 50,
                  'retry_on_timeout': True,
              },
              'COMPRESSOR': 'django_redis.compressors.zlib.ZlibCompressor',
              'IGNORE_EXCEPTIONS': True,  # Don't crash if Redis is down
          },
          'KEY_PREFIX': 'tourbin',
          'TIMEOUT': 300,  # Default timeout 5 minutes
      }
  }
  ```
- [ ] **Install django-redis**: Add `django-redis==5.4.0` to requirements
- [ ] **Use cache for session storage:**
  ```python
  SESSION_ENGINE = 'django.contrib.sessions.backends.cache'
  SESSION_CACHE_ALIAS = 'default'
  ```
- [ ] **Implement view-level caching** for frequently accessed endpoints
- [ ] **Implement template fragment caching** where appropriate
- [ ] **Cache database queries** using `cache.get()` / `cache.set()` patterns

### 5. Static & Media Files Optimization

- [ ] **Use CDN** (CloudFront, Cloudflare, etc.) for static/media files
- [ ] **Configure `STATIC_URL`** to point to CDN in production
- [ ] **Configure `MEDIA_URL`** to point to CDN or S3-compatible storage
- [ ] **Use WhiteNoise** for static file serving: Add `whitenoise==6.6.0`
  ```python
  MIDDLEWARE = [
      'django.middleware.security.SecurityMiddleware',
      'whitenoise.middleware.WhiteNoiseMiddleware',  # Add this
      # ... rest of middleware
  ]
  STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'
  ```
- [ ] **Enable gzip compression** in Nginx for static files
- [ ] **Optimize images**: Implement image optimization pipeline (Pillow, WebP conversion)

---

## 🟡 PERFORMANCE - High Traffic Optimization

### 6. Horizontal Scaling & Load Balancing

- [ ] **Multiple Django instances**: Scale `web-backend` service to 3-5 replicas
- [ ] **Load balancer configuration**: Update `docker-compose.yml` or use external load balancer
  ```yaml
  web-backend:
    deploy:
      replicas: 3  # Multiple instances
    # ... rest of config
  ```
- [ ] **Sticky sessions** (if needed): Configure session affinity in load balancer
- [ ] **Health checks**: Configure proper health check endpoints (`/health/`, `/healthz/`)
- [ ] **Circuit breaker**: Implement circuit breaker pattern for external API calls

### 7. Nginx Configuration Optimization

**Current Issue:** Basic Nginx config, no performance tuning.

**Actions Required:**
- [ ] **Update `nginx/default.conf`** with production optimizations:
  ```nginx
  # Worker processes
  worker_processes auto;
  worker_connections 1024;
  
  # Gzip compression
  gzip on;
  gzip_vary on;
  gzip_min_length 1000;
  gzip_types text/plain text/css application/json application/javascript text/xml application/xml;
  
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
  
  # Upstream load balancing
  upstream django_backend {
      least_conn;  # or ip_hash for sticky sessions
      server web-backend:8000 max_fails=3 fail_timeout=30s;
      # Add more backend servers here for scaling
  }
  
  # Rate limiting
  limit_req_zone $binary_remote_addr zone=api_limit:10m rate=10r/s;
  limit_req zone=api_limit burst=20 nodelay;
  
  location / {
      proxy_pass http://django_backend;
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
  ```
- [ ] **Enable HTTP/2** if using HTTPS
- [ ] **Implement rate limiting** per IP/user
- [ ] **Cache headers** for static assets (already configured, verify)

### 8. Celery Configuration Optimization

**Actions Required:**
- [ ] **Scale Celery workers**: Add multiple worker instances
  ```yaml
  web-celery-worker:
    deploy:
      replicas: 3  # Multiple workers
    command: celery -A tourbin worker --loglevel=info --concurrency=4
  ```
- [ ] **Optimize concurrency**: `--concurrency=4` per worker (adjust based on CPU)
- [ ] **Configure task routing** for different priority queues
- [ ] **Enable task result expiration** to prevent Redis memory issues
- [ ] **Monitor task queue length** to prevent backlog
- [ ] **Implement task retries** with exponential backoff

### 9. Database Query Optimization

- [ ] **Use `select_related()`** and `prefetch_related()` to prevent N+1 queries
- [ ] **Add database indexes** on:
  - Foreign keys
  - Frequently filtered/ordered fields
  - Fields used in JOIN operations
- [ ] **Enable `django.db.backends` logging** temporarily to identify slow queries
- [ ] **Use `only()` and `defer()`** to limit queryset fields
- [ ] **Implement database read replicas** for read-heavy operations (if needed)
- [ ] **Review all views** for query optimization opportunities
- [ ] **Use database connection pooling** (already mentioned in section 3)

### 10. API Response Optimization

- [ ] **Implement pagination** on all list endpoints (if not already present)
- [ ] **Compress API responses** (gzip at Nginx level)
- [ ] **Use ETags** for cache validation
- [ ] **Implement response caching** headers (`Cache-Control`, `Expires`)
- [ ] **Limit response payload size** (remove unnecessary fields)
- [ ] **Implement GraphQL** or field selection for flexible responses (optional, for future)

---

## 🟢 MONITORING & OBSERVABILITY

### 11. Application Performance Monitoring (APM)

- [ ] **Install Sentry** for error tracking:
  ```bash
  pip install sentry-sdk
  ```
  ```python
  import sentry_sdk
  from sentry_sdk.integrations.django import DjangoIntegration
  from sentry_sdk.integrations.celery import CeleryIntegration
  
  sentry_sdk.init(
      dsn="YOUR_SENTRY_DSN",
      integrations=[DjangoIntegration(), CeleryIntegration()],
      traces_sample_rate=0.1,  # 10% of transactions
      send_default_pii=False,
      environment=env('ENVIRONMENT', default='production'),
  )
  ```
- [ ] **Install New Relic** or **Datadog APM** (alternative to Sentry)
- [ ] **Configure error alerting** (email, Slack, PagerDuty)

### 12. Logging & Log Aggregation

**Current Issue:** Basic file logging, no centralized log management.

**Actions Required:**
- [ ] **Update logging configuration** in `settings.py`:
  ```python
  LOGGING = {
      'version': 1,
      'disable_existing_loggers': False,
      'formatters': {
          'verbose': {
              'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
              'style': '{',
          },
          'json': {  # JSON format for log aggregation
              'format': '{"level": "{levelname}", "time": "{asctime}", "module": "{module}", "message": "{message}"}',
              'style': '{',
          },
      },
      'handlers': {
          'console': {
              'class': 'logging.StreamHandler',
              'formatter': 'json',  # Use JSON for structured logging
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
              'handlers': ['console', 'file'],
              'level': 'INFO',
              'propagate': False,
          },
          'tourbin': {  # Your app
              'handlers': ['console', 'file'],
              'level': 'INFO',
              'propagate': False,
          },
      },
  }
  ```
- [ ] **Set up log aggregation**: ELK Stack (Elasticsearch, Logstash, Kibana) or CloudWatch/GCP Logging
- [ ] **Configure log rotation** to prevent disk space issues
- [ ] **Implement structured logging** (JSON format) for better parsing
- [ ] **Set log retention policies** (30-90 days)

### 13. Metrics & Monitoring

- [ ] **Install Prometheus client** for metrics:
  ```bash
  pip install django-prometheus
  ```
  ```python
  INSTALLED_APPS = [
      # ... existing apps
      'django_prometheus',
  ]
  
  MIDDLEWARE = [
      'django_prometheus.middleware.PrometheusBeforeMiddleware',
      # ... existing middleware
      'django_prometheus.middleware.PrometheusAfterMiddleware',
  ]
  
  # Add metrics endpoint
  urlpatterns = [
      path('metrics/', include('django_prometheus.urls')),
      # ... rest of URLs
  ]
  ```
- [ ] **Install Grafana** for visualization (or use Prometheus + Grafana stack)
- [ ] **Monitor key metrics:**
  - Request rate (requests/second)
  - Response time (p50, p95, p99)
  - Error rate (4xx, 5xx)
  - Database connection pool usage
  - Redis memory usage
  - Celery queue length
  - CPU/Memory usage per container
- [ ] **Set up alerting rules:**
  - Response time > 1 second (p95)
  - Error rate > 1%
  - Database connection pool exhaustion
  - Redis memory > 80%
  - Disk space < 20%

### 14. Health Checks & Status Endpoints

- [ ] **Create health check endpoint** (`/health/`):
  ```python
  # core/views.py or create new file
  from django.http import JsonResponse
  from django.db import connection
  from django.core.cache import cache
  import redis
  
  def health_check(request):
      checks = {
          'status': 'healthy',
          'database': 'unknown',
          'cache': 'unknown',
          'celery': 'unknown',
      }
      
      # Check database
      try:
          connection.ensure_connection()
          checks['database'] = 'connected'
      except Exception as e:
          checks['database'] = f'error: {str(e)}'
          checks['status'] = 'unhealthy'
      
      # Check cache
      try:
          cache.set('health_check', 'ok', 10)
          if cache.get('health_check') == 'ok':
              checks['cache'] = 'connected'
      except Exception as e:
          checks['cache'] = f'error: {str(e)}'
          checks['status'] = 'unhealthy'
      
      status_code = 200 if checks['status'] == 'healthy' else 503
      return JsonResponse(checks, status=status_code)
  ```
- [ ] **Add to URLs:**
  ```python
  path('health/', health_check, name='health'),
  ```
- [ ] **Configure Docker health checks** in `docker-compose.yml`
- [ ] **Implement readiness probe** (separate from liveness)

### 15. Database Monitoring

- [ ] **Enable PostgreSQL slow query log**:
  ```sql
  -- In PostgreSQL config (postgresql.conf)
  log_min_duration_statement = 1000  # Log queries > 1 second
  log_line_prefix = '%t [%p]: [%l-1] user=%u,db=%d,app=%a,client=%h '
  ```
- [ ] **Install pg_stat_statements** extension for query statistics
- [ ] **Monitor database metrics:**
  - Connection count
  - Query performance (slow queries)
  - Database size
  - Table/index bloat
  - Lock contention
- [ ] **Set up database backups** (automated daily backups)
- [ ] **Test backup restoration** process

### 16. Infrastructure Monitoring

- [ ] **Monitor container resources:**
  - CPU usage per container
  - Memory usage per container
  - Disk I/O
  - Network bandwidth
- [ ] **Use cAdvisor** or container-native monitoring tools
- [ ] **Set up resource alerts:**
  - CPU > 80%
  - Memory > 85%
  - Disk > 80%
- [ ] **Monitor Docker daemon health**

---

## 🔵 RELIABILITY & RESILIENCE

### 17. Error Handling & Resilience

- [ ] **Implement retry logic** for external API calls (payment gateway, SMS, etc.)
- [ ] **Add circuit breakers** for external services
- [ ] **Implement graceful degradation** (serve cached data if service is down)
- [ ] **Add request timeout handling** for long-running operations
- [ ] **Implement idempotency keys** for critical operations (payments, bookings)

### 18. Backup & Disaster Recovery

- [ ] **Automated database backups** (daily, with 30-day retention)
- [ ] **Backup media files** to cloud storage (S3, etc.)
- [ ] **Document disaster recovery procedure**
- [ ] **Test backup restoration** quarterly
- [ ] **Set up database replication** (read replicas, hot standby)

### 19. Rate Limiting & DDoS Protection

- [ ] **Implement rate limiting** at Nginx level (already mentioned)
- [ ] **Use Django-ratelimit** for application-level rate limiting:
  ```python
  pip install django-ratelimit
  ```
- [ ] **Configure Cloudflare** or similar CDN for DDoS protection
- [ ] **Implement IP whitelisting/blacklisting**
- [ ] **Monitor for suspicious traffic patterns**

### 20. Scalability Planning

- [ ] **Load testing:** Use Locust or JMeter to test 500 req/sec capacity
- [ ] **Stress testing:** Test beyond 500 req/sec to find breaking points
- [ ] **Capacity planning:** Document scaling thresholds
- [ ] **Auto-scaling setup:** Configure auto-scaling based on metrics (if using cloud)
- [ ] **Database read replicas:** For read-heavy workloads

---

## 🟣 DEVELOPMENT & DEPLOYMENT

### 21. CI/CD Pipeline

- [ ] **Set up CI/CD pipeline** (GitHub Actions, GitLab CI, Jenkins)
- [ ] **Automated testing:** Run tests on every push
- [ ] **Automated security scanning:** Dependency vulnerability scanning
- [ ] **Automated deployment:** Deploy to staging/production
- [ ] **Blue-green deployment:** Zero-downtime deployments
- [ ] **Rollback procedures:** Document and test rollback process

### 22. Environment Management

- [ ] **Separate environments:** Dev, Staging, Production
- [ ] **Environment-specific configs:** Use `.env` files or secrets management
- [ ] **Secrets management:** Use AWS Secrets Manager, HashiCorp Vault, or similar
- [ ] **Environment variables documentation:** Document all required env vars

### 23. Documentation

- [ ] **API documentation:** Keep Swagger/OpenAPI docs updated
- [ ] **Runbook documentation:** Operational procedures
- [ ] **Architecture diagrams:** Document system architecture
- [ ] **Deployment guide:** Step-by-step deployment instructions
- [ ] **Troubleshooting guide:** Common issues and solutions

---

## 📊 ESTIMATED CAPACITY & RESOURCES

For **500 requests/second**, recommended infrastructure:

### Minimum Requirements:
- **Django Workers:** 8-16 Gunicorn workers (or 4-8 Uvicorn workers with async)
- **Database:** PostgreSQL with connection pooling (PgBouncer) - 20-50 connections
- **Redis:** 2-4 GB memory (for caching + Celery)
- **Application Servers:** 2-3 instances (for redundancy)
- **Load Balancer:** Nginx or cloud load balancer
- **CPU:** 4-8 cores per application server
- **RAM:** 8-16 GB per application server

### Monitoring Stack:
- **Prometheus** + **Grafana** (or cloud monitoring solution)
- **Sentry** (error tracking)
- **ELK Stack** or cloud logging (log aggregation)

---

## ✅ DEPLOYMENT PRIORITY ORDER

1. **Week 1 (Critical):**
   - Replace runserver with Gunicorn
   - Security hardening (DEBUG=False, SECRET_KEY, HTTPS)
   - Basic monitoring (Sentry, health checks)

2. **Week 2 (Performance):**
   - Redis caching configuration
   - Database connection pooling
   - Nginx optimization
   - Load testing

3. **Week 3 (Monitoring):**
   - Full monitoring stack (Prometheus, Grafana)
   - Log aggregation
   - Alerting setup

4. **Week 4 (Optimization):**
   - Query optimization
   - Horizontal scaling
   - CDN setup
   - Final load testing

---

## 📝 NOTES

- Test all changes in staging environment first
- Perform load testing after each major change
- Monitor metrics continuously during and after deployment
- Document any custom configurations or workarounds
- Review and update this checklist regularly as the system evolves


