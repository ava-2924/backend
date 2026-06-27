# How to Start Celery Worker for Payment Verification

## Problem
Payment verification tasks are not running because Celery worker is not started.

## Solution: Start Celery Worker

### Option 1: Start in Separate Terminal (Recommended)

Open a new terminal and run:

```bash
cd tourbin-back-master/tourbin-back-master
source ../../env/bin/activate  # If using virtual environment
celery -A tourbin worker --loglevel=info
```

**Expected Output:**
```
celery@hostname ready.
[INFO] Connected to redis://...
[INFO] Tasks registered: payment.verify_payment_recurring, payment.verify_pending_payments
```

---

### Option 2: Start in Background (Linux/Mac)

```bash
celery -A tourbin worker --loglevel=info --detach --logfile=celery.log
```

---

### Option 3: Start with Auto-reload (Development)

```bash
celery -A tourbin worker --loglevel=info --reload
```

---

## Verify Worker is Running

```bash
celery -A tourbin inspect active
```

Should show:
```
celery@hostname: OK
```

---

## After Starting Worker

1. **New payments** will automatically get verification tasks scheduled
2. **Existing INITIATED payments** should be checked by the backup task (runs every 10 minutes)
3. **Or manually verify** using the diagnostic command with `--execute` flag

---

## For Your Current Expired Payments

You have 2 expired payments. You can:

1. **Manually verify them** (they're expired, so they'll be marked as FAILED):
   ```bash
   python manage.py test_payment_verification PAY-FBC741C2B687 --execute
   python manage.py test_payment_verification PAY-AAB5098A8216 --execute
   ```

2. **Or wait** for the backup task to catch them (runs every 10 minutes if Celery Beat is running)

---

## Quick Start Commands

**Terminal 1 - Django:**
```bash
cd tourbin-back-master/tourbin-back-master
python manage.py runserver
```

**Terminal 2 - Celery Worker:**
```bash
cd tourbin-back-master/tourbin-back-master
celery -A tourbin worker --loglevel=info
```

**Terminal 3 - Celery Beat (Optional, for backup task):**
```bash
cd tourbin-back-master/tourbin-back-master
celery -A tourbin beat --loglevel=info
```

---

## Troubleshooting

### Redis Connection Error

If you see Redis connection errors:
1. Check Redis is running: `redis-cli ping` (should return `PONG`)
2. Check `CELERY_BROKER_URL` in `.env` file
3. Verify Redis password is correct

### Worker Not Starting

Check:
- Virtual environment is activated
- Redis is accessible
- `CELERY_BROKER_URL` is set correctly in settings

### Tasks Not Executing

Check:
- Worker is running (`celery -A tourbin inspect active`)
- Tasks are registered (`celery -A tourbin inspect registered`)
- Check worker logs for errors

