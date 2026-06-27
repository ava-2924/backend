# ✅ Simple Fix: Add Redis Password

## The Problem
```
redis.exceptions.AuthenticationError: Authentication required.
```

Your Redis server requires a password, but it's not configured.

---

## 🎯 Solution: Create `.env` file with Redis password

### Step 1: Create a file named `.env` in `tourbin-back-master` folder

Create the file manually or use PowerShell:
```powershell
cd tourbin-back-master
New-Item -Path ".env" -ItemType File
notepad .env
```

---

### Step 2: Copy this content into `.env` file:

```env
# Django Settings
DEBUG=True
SECRET_KEY=django-insecure-local-dev-key-change-for-production
ALLOWED_HOSTS=localhost,127.0.0.1
CORS_ALLOWED_ORIGINS=http://localhost:8000,http://127.0.0.1:8000
CSRF_TRUSTED_ORIGINS=http://localhost:8000,http://127.0.0.1:8000

# Database Settings
DATABASE_NAME=tourbin8
DATABASE_USER=postgres
DATABASE_PASSWORD=new_password
DATABASE_HOST=localhost
DATABASE_PORT=5432

# Celery Settings with Redis Password
# Replace YOUR_REDIS_PASSWORD with your actual Redis password
CELERY_BROKER_URL=redis://:YOUR_REDIS_PASSWORD@localhost:6379/0
CELERY_RESULT_BACKEND=redis://:YOUR_REDIS_PASSWORD@localhost:6379/0
```

---

### Step 3: Edit the CELERY lines

**Replace `YOUR_REDIS_PASSWORD` with your actual Redis password**

For example, if your Redis password is `mypass123`, it should be:
```env
CELERY_BROKER_URL=redis://:mypass123@localhost:6379/0
CELERY_RESULT_BACKEND=redis://:mypass123@localhost:6379/0
```

**Note:** The `:` before the password is required! Format is `redis://:PASSWORD@host:port/db`

---

### Step 4: Set environment variable (IMPORTANT!)

Before running Django/Celery, tell them to use this `.env` file:

```powershell
$env:DJANGO_ENV_FILE = ".env"
```

**To make it permanent**, add to PowerShell profile:
```powershell
Add-Content $PROFILE '$env:DJANGO_ENV_FILE = ".env"'
```

---

### Step 5: Restart Django and Celery

**Terminal 1 - Django:**
```powershell
cd tourbin-back-master
$env:DJANGO_ENV_FILE = ".env"
python manage.py runserver
```

**Terminal 2 - Celery:**
```powershell
cd tourbin-back-master
$env:DJANGO_ENV_FILE = ".env"
celery -A tourbin worker --loglevel=info --pool=solo
```

---

## 🧪 Test It

```powershell
python debug_registration.py
```

You should see:
```
✓ SUCCESS! Check Celery terminal for OTP code.
```

---

## 📋 How to Find Your Redis Password

### Option 1: Check Redis config file
```powershell
# Look for requirepass in redis.conf
Get-Content "C:\Program Files\Redis\redis.windows.conf" | Select-String "requirepass"
```

### Option 2: If you don't have a password
If Redis doesn't require a password, use:
```env
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0
```
(No password, no `:` before localhost)

### Option 3: Set a new Redis password
Edit your Redis config and add:
```
requirepass yourpassword123
```

---

## ⚡ Quick Reference

**Redis URL format WITH password:**
```
redis://:PASSWORD@localhost:6379/0
```

**Redis URL format WITHOUT password:**
```
redis://localhost:6379/0
```

**Where to put it:**
In the `.env` file in `tourbin-back-master` directory

**Remember:**
- Set `$env:DJANGO_ENV_FILE = ".env"` before running Django/Celery
- Restart both Django and Celery after creating `.env`

---

## ✅ That's It!

No package installation needed. Just:
1. Create `.env` file
2. Add your Redis password
3. Set environment variable
4. Restart servers

Done! 🎉

