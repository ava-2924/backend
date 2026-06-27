# Celery Worker Auto-Start Options

## Current Situation

**Celery worker does NOT start automatically with `runserver`.**

Currently, you need to manually start Celery worker in a separate terminal:
```bash
celery -A tourbin worker --loglevel=info
```

---

## Options to Auto-Start Celery Worker

### Option 1: Use Docker Compose (Recommended for Production)

Add a Celery worker service to `docker-compose.yml`:

```yaml
services:
  # ... existing services ...
  
  web-celery-worker:
    image: new-back:v1.7
    container_name: web-celery-worker
    env_file: ./.env.prod
    command: celery -A tourbin worker --loglevel=info
    environment:
      DATABASE_HOST: web-db
      REDIS_HOST: web-redis
      REDIS_PORT: 6379
    volumes:
      - .:/app
    depends_on:
      web-redis:
        condition: service_healthy
      web-db:
        condition: service_healthy
    networks:
      - web_net
    restart: unless-stopped

  web-celery-beat:
    image: new-back:v1.7
    container_name: web-celery-beat
    env_file: ./.env.prod
    command: celery -A tourbin beat --loglevel=info
    environment:
      DATABASE_HOST: web-db
      REDIS_HOST: web-redis
      REDIS_PORT: 6379
    volumes:
      - .:/app
    depends_on:
      web-redis:
        condition: service_healthy
      web-db:
        condition: service_healthy
    networks:
      - web_net
    restart: unless-stopped
```

Then start everything with:
```bash
docker-compose up -d
```

---

### Option 2: Development Script (For Local Development)

Create a startup script `start_dev.sh`:

```bash
#!/bin/bash
# Start Django and Celery together for development

# Start Celery worker in background
celery -A tourbin worker --loglevel=info &
CELERY_PID=$!

# Start Django server
python manage.py runserver

# When Django stops, kill Celery worker
kill $CELERY_PID
```

Or for Windows PowerShell, create `start_dev.ps1`:

```powershell
# Start Celery worker in background job
$celeryJob = Start-Job -ScriptBlock {
    cd tourbin-back-master\tourbin-back-master
    celery -A tourbin worker --loglevel=info
}

# Start Django server
python manage.py runserver

# Clean up when done
Stop-Job $celeryJob
Remove-Job $celeryJob
```

---

### Option 3: Use Django Management Command Wrapper

Create a custom management command that starts both:

**NOT RECOMMENDED** - Celery worker should run as a separate process. Running it in the same process as Django can cause issues.

---

### Option 4: Use Supervisor (Linux/Mac Production)

Install supervisor and create a config file:

```ini
[program:celery-worker]
command=/path/to/venv/bin/celery -A tourbin worker --loglevel=info
directory=/path/to/tourbin-back-master/tourbin-back-master
user=www-data
autostart=true
autorestart=true
redirect_stderr=true
stdout_logfile=/var/log/celery-worker.log
```

---

## Recommendation

- **Development**: Use separate terminals (current approach) or a startup script
- **Production**: Use Docker Compose with separate services (Option 1) or Supervisor (Option 4)

---

## Why Separate Processes?

1. **Different lifecycle**: Django server can restart without affecting worker
2. **Resource isolation**: Worker can use different resources
3. **Scalability**: Can run multiple workers on different machines
4. **Debugging**: Easier to debug when processes are separate
5. **Best practice**: Industry standard approach

---

## Current Manual Start (Simplest for Development)

**Terminal 1:**
```bash
python manage.py runserver
```

**Terminal 2:**
```bash
celery -A tourbin worker --loglevel=info
```

**Terminal 3 (Optional):**
```bash
celery -A tourbin beat --loglevel=info
```

This is perfectly fine for development! ✅

