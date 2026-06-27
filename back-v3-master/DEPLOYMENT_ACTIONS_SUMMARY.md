# Deployment Actions Summary

Quick reference checklist for production deployment (500 users/sec capacity).

## 🔴 CRITICAL - Must Complete Before Launch

### 1. Production WSGI Server
- [ ] Add `gunicorn==21.2.0` to requirements_dev.txt
- [ ] Replace `runserver` with Gunicorn in docker-compose.yml (4-8 workers)
- [ ] Configure worker timeouts and recycling

### 2. Security Hardening
- [ ] Set `DEBUG=False` in production .env
- [ ] Generate new strong `SECRET_KEY`
- [ ] Disable `CORS_ALLOW_ALL_ORIGINS`, set specific origins
- [ ] Enable HTTPS security settings (SECURE_SSL_REDIRECT, HSTS, secure cookies)
- [ ] Use strong database and Redis passwords

### 3. Database Connection Pooling
- [ ] Install `psycopg[binary,pool]` or set up PgBouncer
- [ ] Configure connection pool in DATABASES settings
- [ ] Set `CONN_MAX_AGE=0` when using pooling

### 4. Redis Caching
- [ ] Install `django-redis==5.4.0`
- [ ] Configure CACHES in settings.py with Redis backend
- [ ] Switch SESSION_ENGINE to cache backend
- [ ] Implement view-level caching for frequently accessed endpoints

### 5. Static/Media Files
- [ ] Install `whitenoise==6.6.0` for static file serving
- [ ] Configure WhiteNoise middleware
- [ ] Set up CDN for production (or configure later)

## 🟡 PERFORMANCE - High Traffic Optimization

### 6. Horizontal Scaling
- [ ] Scale web-backend service to 3-5 replicas
- [ ] Configure load balancer (update Nginx upstream)
- [ ] Add health check endpoints

### 7. Nginx Optimization
- [ ] Update nginx/default.conf with performance settings
- [ ] Configure upstream load balancing
- [ ] Add rate limiting (10 req/sec per IP)
- [ ] Enable gzip compression
- [ ] Configure buffer sizes and timeouts

### 8. Celery Optimization
- [ ] Scale Celery workers (3+ replicas)
- [ ] Configure concurrency (--concurrency=4 per worker)
- [ ] Set up task result expiration

### 9. Database Optimization
- [ ] Review and add indexes on foreign keys and frequently queried fields
- [ ] Use `select_related()` and `prefetch_related()` to prevent N+1 queries
- [ ] Enable slow query logging
- [ ] Review all views for query optimization

### 10. API Response Optimization
- [ ] Implement pagination on all list endpoints
- [ ] Add response caching headers
- [ ] Compress API responses (gzip)

## 🟢 MONITORING & OBSERVABILITY

### 11. Error Tracking
- [ ] Install `sentry-sdk==1.40.0`
- [ ] Configure Sentry in settings.py
- [ ] Set up error alerting (email/Slack)

### 12. Logging
- [ ] Update logging configuration for structured JSON logs
- [ ] Configure log rotation
- [ ] Set up log aggregation (ELK or cloud logging)

### 13. Metrics & Monitoring
- [ ] Install `django-prometheus==2.3.1`
- [ ] Set up Prometheus metrics endpoint (/metrics/)
- [ ] Install Grafana or use cloud monitoring
- [ ] Configure dashboards for key metrics:
  - Request rate, response time (p50/p95/p99), error rate
  - Database connection pool usage
  - Redis memory usage
  - Celery queue length
  - CPU/Memory per container

### 14. Health Checks
- [ ] Create /health/ endpoint
- [ ] Configure Docker health checks in docker-compose.yml
- [ ] Add health checks to load balancer

### 15. Database Monitoring
- [ ] Enable PostgreSQL slow query log
- [ ] Install pg_stat_statements extension
- [ ] Monitor connection count, query performance, database size

### 16. Infrastructure Monitoring
- [ ] Monitor container resources (CPU, Memory, Disk, Network)
- [ ] Set up resource alerts (CPU > 80%, Memory > 85%)
- [ ] Use cAdvisor or container-native monitoring

## 🔵 RELIABILITY & RESILIENCE

### 17. Error Handling
- [ ] Implement retry logic for external API calls
- [ ] Add circuit breakers for external services
- [ ] Implement graceful degradation

### 18. Backup & Disaster Recovery
- [ ] Set up automated database backups (daily, 30-day retention)
- [ ] Backup media files to cloud storage
- [ ] Document disaster recovery procedure
- [ ] Test backup restoration

### 19. Rate Limiting & DDoS Protection
- [ ] Implement rate limiting at Nginx level
- [ ] Install django-ratelimit for application-level rate limiting
- [ ] Configure Cloudflare or similar CDN for DDoS protection
- [ ] Monitor for suspicious traffic patterns

### 20. Scalability Testing
- [ ] Load test with Locust/JMeter (target: 500 req/sec)
- [ ] Stress test beyond capacity to find breaking points
- [ ] Document scaling thresholds
- [ ] Set up auto-scaling (if using cloud)

## 🔧 CODE CHANGES REQUIRED

### Files to Modify:
1. **requirements_dev.txt** - Add dependencies
2. **tourbin/settings.py** - Add caching, security, monitoring configs
3. **docker-compose.yml** - Update command, add health checks
4. **nginx/default.conf** - Optimize configuration
5. **core/views.py** - Add health check endpoint
6. **tourbin/urls.py** - Add health and metrics endpoints
7. **env.prod.template** - Add new environment variables

### New Files to Create:
1. **DEPLOYMENT_CHECKLIST.md** - Comprehensive checklist (✓ Created)
2. **QUICK_START_PRODUCTION_SETUP.md** - Implementation guide (✓ Created)
3. **loadtest.py** - Load testing script (optional)

## 📦 NEW DEPENDENCIES TO ADD

```txt
gunicorn==21.2.0
django-redis==5.4.0
sentry-sdk==1.40.0
whitenoise==6.6.0
django-prometheus==2.3.1
psycopg[binary,pool]==3.2.0
```

## 🔐 ENVIRONMENT VARIABLES TO ADD

Add to `.env.prod`:
```bash
ENVIRONMENT=production
SENTRY_DSN=your-sentry-dsn-here
REDIS_CACHE_URL=redis://:password@web-redis:6379/1
SECURE_SSL_REDIRECT=True
SECURE_HSTS_SECONDS=31536000
CORS_ALLOW_ALL_ORIGINS=False
CORS_ALLOWED_ORIGINS=https://v2.tourbin.ai,https://www.tourbin.ai
```

## 📊 INFRASTRUCTURE REQUIREMENTS

### Minimum for 500 req/sec:
- **Application Servers:** 2-3 instances
- **Django Workers:** 8-16 per instance (4-8 if using async)
- **Database:** PostgreSQL with PgBouncer (20-50 connections)
- **Redis:** 2-4 GB memory
- **CPU:** 4-8 cores per server
- **RAM:** 8-16 GB per server
- **Load Balancer:** Nginx or cloud LB

### Monitoring Stack:
- Prometheus + Grafana (or cloud monitoring)
- Sentry (error tracking)
- ELK Stack or cloud logging

## ✅ DEPLOYMENT STEPS (Quick Reference)

1. **Week 1 - Critical:**
   - Replace runserver → Gunicorn
   - Security hardening
   - Basic monitoring (Sentry)

2. **Week 2 - Performance:**
   - Redis caching
   - Database pooling
   - Nginx optimization
   - Load testing

3. **Week 3 - Monitoring:**
   - Prometheus + Grafana
   - Log aggregation
   - Alerting

4. **Week 4 - Optimization:**
   - Query optimization
   - Horizontal scaling
   - CDN setup
   - Final load testing

## 📝 NOTES

- All changes should be tested in staging first
- Perform load testing after major changes
- Monitor metrics continuously
- Document any custom configurations
- Update this checklist as system evolves

---

**For detailed implementation instructions, see:**
- `QUICK_START_PRODUCTION_SETUP.md` - Code examples and step-by-step guide
- `DEPLOYMENT_CHECKLIST.md` - Comprehensive checklist with explanations


