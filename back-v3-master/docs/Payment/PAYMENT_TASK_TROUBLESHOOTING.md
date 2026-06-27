# Payment Verification Task Troubleshooting Guide

## Problem: Celery Task Not Working / Payment Status Not Changing

If the payment verification task is not working, follow these steps to diagnose and fix the issue.

## Step 1: Check if Celery Worker is Running

The task requires Celery worker to be running:

```bash
# Check if Celery worker is running
celery -A tourbin inspect active

# If no workers found, start one:
celery -A tourbin worker --loglevel=info
```

**Expected Output:**
```
celery@hostname ready.
```

If you see "No nodes replied", the Celery worker is not running.

---

## Step 2: Check if Task is Scheduled

After initiating a payment, check if the task was scheduled:

```bash
# Using Django shell
python manage.py shell
```

```python
from payment.tasks import verify_payment_recurring
from payment.models import Payment

# Get a payment
payment = Payment.objects.filter(status='INITIATED').first()
if payment:
    print(f"Payment ID: {payment.payment_id}")
    
    # Try to schedule the task
    result = verify_payment_recurring.delay(payment.payment_id, 0)
    print(f"Task scheduled: {result.id}")
```

---

## Step 3: Use the Diagnostic Command

We've created a management command to diagnose issues:

```bash
# List all INITIATED payments
python manage.py test_payment_verification

# Check a specific payment
python manage.py test_payment_verification PAY-ABC123DEF456

# Actually execute verification (dry-run by default)
python manage.py test_payment_verification PAY-ABC123DEF456 --execute

# Check all INITIATED payments
python manage.py test_payment_verification --all --execute
```

This command will:
- Check if Celery workers are running
- Show payment details
- Test task execution
- Show errors if any

---

## Step 4: Check Celery Logs

Monitor Celery worker logs for errors:

```bash
# Run Celery with verbose logging
celery -A tourbin worker --loglevel=debug
```

Look for:
- `[PAYMENT_VERIFY]` log messages
- Task execution errors
- Connection errors to broker (Redis)

---

## Step 5: Test Task Manually

Test the task directly (synchronously) to see if it works:

```bash
python manage.py shell
```

```python
from payment.tasks import verify_payment_recurring
from payment.models import Payment

# Get a payment
payment = Payment.objects.filter(status='INITIATED').first()

if payment:
    # Call task directly (not async)
    result = verify_payment_recurring(payment.payment_id, 0)
    print(f"Result: {result}")
    
    # Check payment status
    payment.refresh_from_db()
    print(f"Payment status: {payment.status}")
```

---

## Step 6: Check Common Issues

### Issue 1: Celery Worker Not Running
**Symptom:** Tasks are scheduled but never execute
**Solution:**
```bash
celery -A tourbin worker --loglevel=info
```

### Issue 2: Redis Connection Failed
**Symptom:** Error about broker connection
**Solution:** Check Redis is running and `CELERY_BROKER_URL` is correct in `.env`

### Issue 3: Task Not Registered
**Symptom:** Task not found error
**Solution:** Ensure `payment/tasks.py` exists and Celery autodiscovery is enabled

### Issue 4: Payment Already Verified
**Symptom:** Task runs but status doesn't change
**Solution:** Task stops if payment is already `SUCCESS` or `FAILED`

### Issue 5: Payment Link Expired
**Symptom:** Payment marked as FAILED immediately
**Solution:** Payment links expire after 30 minutes. Check `initiated_at` timestamp

---

## Step 7: Verify Task Scheduling

Check if tasks are being scheduled when payment is initiated:

```bash
# Watch Celery logs in real-time
celery -A tourbin worker --loglevel=info | grep -i payment
```

When you initiate a payment via API, you should see:
```
[INFO] Scheduled recurring payment verification for payment PAY-XXX. Task ID: xxx-xxx-xxx
```

---

## Step 8: Check Task Execution

After 2 minutes (first check), you should see in Celery logs:

```
[INFO] [PAYMENT_VERIFY] Starting verification check for payment PAY-XXX (check #1)
[INFO] [PAYMENT_VERIFY] Payment PAY-XXX found. Status: INITIATED, Authority: A0000...
```

If payment is successful:
```
[INFO] Payment PAY-XXX verified successfully via recurring check (check #1). RefID: 123456789
```

If payment not completed yet:
```
[INFO] Payment PAY-XXX not yet completed (check #1). Error: ... Will check again in 120 seconds.
```

---

## Step 9: Force Immediate Verification

To test without waiting 2 minutes:

```bash
python manage.py shell
```

```python
from payment.tasks import verify_payment_recurring
from payment.models import Payment

payment = Payment.objects.filter(status='INITIATED').first()
if payment:
    # Execute immediately (no countdown)
    result = verify_payment_recurring.apply_async(
        args=[payment.payment_id, 0],
        countdown=0  # Immediate execution
    )
    print(f"Task scheduled immediately: {result.id}")
```

Or use the management command:
```bash
python manage.py test_payment_verification PAY-XXX --execute
```

---

## Step 10: Check Database State

Verify payment state in database:

```bash
python manage.py shell
```

```python
from payment.models import Payment
from django.utils import timezone
from datetime import timedelta

# Check INITIATED payments
payments = Payment.objects.filter(status='INITIATED')
print(f"Found {payments.count()} INITIATED payments:")

for p in payments:
    time_ago = timezone.now() - p.initiated_at if p.initiated_at else None
    mins = time_ago.total_seconds() / 60 if time_ago else 0
    print(f"  {p.payment_id} | Initiated: {mins:.1f} min ago | Authority: {p.authority}")
```

---

## Quick Checklist

- [ ] Celery worker is running
- [ ] Redis broker is accessible
- [ ] Task is registered (check with `celery -A tourbin inspect registered`)
- [ ] Payment has `authority` set
- [ ] Payment has `initiated_at` timestamp
- [ ] Payment status is `INITIATED`
- [ ] Payment link hasn't expired (>30 minutes)
- [ ] Check Celery logs for errors
- [ ] Use diagnostic command to test

---

## Still Not Working?

1. **Check Django Logs** - Look for errors when payment is initiated
2. **Check Celery Logs** - Look for task execution errors
3. **Check Redis** - Ensure Redis is running and accessible
4. **Test Task Directly** - Use management command with `--execute` flag
5. **Verify Configuration** - Check `PAYMENT_CHECK_INTERVAL_SECONDS` and `PAYMENT_LINK_EXPIRATION_MINUTES` in settings

---

## Expected Behavior

1. **Payment Initiated** → Task scheduled (wait 2 minutes)
2. **After 2 minutes** → Task executes, checks payment
3. **If paid** → Status changes to `SUCCESS`, task stops
4. **If not paid** → Task reschedules itself (check again in 2 minutes)
5. **After 30 minutes** → Payment expires, status changes to `FAILED`, task stops

---

## Contact & Support

If issues persist, check:
- Celery worker logs
- Django application logs
- Redis connection
- Task registration status

Use the diagnostic command for detailed information:
```bash
python manage.py test_payment_verification --all --execute
```

