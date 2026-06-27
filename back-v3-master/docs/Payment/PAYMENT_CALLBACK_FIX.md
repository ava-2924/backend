# Payment Callback Fix - Automatic Payment Verification

## Problem
When a user completes payment at the Zarinpal gateway but doesn't return to the callback URL (e.g., closes browser, network issue), the payment status remains `INITIATED` and never gets updated to `SUCCESS` on the backend.

## Solution
Implemented a smart recurring verification system:

### 1. Per-Payment Recurring Verification (Primary Mechanism)
- **Task**: `payment.verify_payment_recurring`
- **Trigger**: Automatically scheduled when payment is initiated
- **Frequency**: Checks every 2 minutes starting 2 minutes after initiation
- **Duration**: Continues checking until payment is verified or link expires (30 minutes)
- **Behavior**:
  - Each payment gets its own recurring task chain
  - Task reschedules itself every 2 minutes until resolved
  - Stops automatically when payment status changes or link expires
  - More efficient than checking all payments periodically
  - Faster detection (2 minutes vs 5 minutes)

### 2. Backup Periodic Verification (Fallback)
- **Task**: `payment.verify_pending_payments`
- **Schedule**: Runs every 10 minutes
- **Function**: Catches any payments that might have been missed by recurring tasks
- **Behavior**: Same as before, but runs less frequently as backup

### 3. Manual Status Check API Endpoint
- **Endpoint**: `GET /api/payment/check-status/?payment_id={payment_id}&verify=true`
- **Function**: Allows frontend to manually check and verify payment status
- **Use Cases**:
  - User clicks "Check Payment Status" button
  - Frontend polling mechanism
  - After user returns to app after payment

## Files Modified/Created

### New Files
1. **`payment/tasks.py`**: Contains Celery tasks for automatic payment verification
   - `verify_payment_recurring(payment_id, check_count)`: Recurring task that checks a single payment and reschedules itself
   - `verify_pending_payments()`: Backup periodic task to check all pending payments

### Modified Files
1. **`payment/views.py`**: Added `PaymentCheckStatusAPIView` for manual status checking
2. **`payment/urls.py`**: Added route for `/check-status/` endpoint
3. **`tourbin/settings.py`**: Added `CELERY_BEAT_SCHEDULE` configuration

## Usage

### Automatic Verification
The recurring tasks are scheduled automatically when payments are initiated. You need Celery Worker running (Celery Beat is optional, only needed for backup task):

```bash
# Run Celery Worker (required)
celery -A tourbin worker --loglevel=info

# Run Celery Beat (optional, for backup task only)
celery -A tourbin beat --loglevel=info
```

**Note**: The primary verification uses recurring tasks that don't require Celery Beat. Each payment gets its own task chain that runs independently.

### Manual Verification via API
```bash
# Check payment status
GET /api/payment/check-status/?payment_id=PAY-ABC123DEF456

# Check and verify payment
GET /api/payment/check-status/?payment_id=PAY-ABC123DEF456&verify=true
```

### Frontend Integration Example
```javascript
// Check payment status when user returns to app
async function checkPaymentStatus(paymentId) {
  const response = await fetch(
    `/api/payment/check-status/?payment_id=${paymentId}&verify=true`,
    {
      headers: {
        'Authorization': `Bearer ${token}`
      }
    }
  );
  const data = await response.json();
  
  if (data.payment.status === 'SUCCESS') {
    // Payment successful!
    showSuccessMessage();
  } else if (data.payment.status === 'FAILED') {
    // Payment failed
    showErrorMessage();
  } else {
    // Still pending - poll again after delay
    setTimeout(() => checkPaymentStatus(paymentId), 5000);
  }
}
```

## Configuration

### Configuration Options

#### Payment Link Expiration
Zarinpal payment links expire after 30 minutes by default. You can configure this in `settings.py`:

```python
PAYMENT_LINK_EXPIRATION_MINUTES = 30  # Default: 30 minutes
```

Or set in `.env`:
```env
PAYMENT_LINK_EXPIRATION_MINUTES=30
```

#### Verification Check Interval
How often to check payment status. Default is every 2 minutes:

```python
PAYMENT_CHECK_INTERVAL_SECONDS = 120  # Default: 2 minutes (120 seconds)
```

Or set in `.env`:
```env
PAYMENT_CHECK_INTERVAL_SECONDS=120
```

#### Backup Task Schedule
The backup periodic task runs every 10 minutes. To change the interval, modify `CELERY_BEAT_SCHEDULE` in `settings.py`:

```python
CELERY_BEAT_SCHEDULE = {
    'verify-pending-payments-backup': {
        'task': 'payment.verify_pending_payments',
        'schedule': crontab(minute='*/10'),  # Change this to adjust interval
        'options': {'expires': 600}
    },
}
```

## Testing

### Test Recurring Task Manually
```python
from payment.tasks import verify_payment_recurring
result = verify_payment_recurring.delay('PAY-ABC123DEF456', 0)
print(result.get())  # Get result
```

### Test Backup Periodic Task Manually
```python
from payment.tasks import verify_pending_payments
result = verify_pending_payments()
print(result)  # {'verified': X, 'failed': Y, 'skipped': Z, 'total_checked': N}
```

## How It Works

1. **Payment Initiated**: When a payment is created, a recurring task is scheduled to start checking after 2 minutes.

2. **Recurring Checks**: Every 2 minutes, the task:
   - Checks if payment is still in `INITIATED` status
   - Verifies payment with Zarinpal API
   - If successful: Updates status to `SUCCESS` and stops
   - If not completed: Reschedules itself for another check in 2 minutes
   - If expired (>30 minutes): Marks as `FAILED` and stops

3. **Backup Task**: Runs every 10 minutes to catch any missed payments (redundancy).

4. **Manual Check**: Frontend can call the API endpoint to manually check status at any time.

## Deployment Notes

1. **Ensure Celery Beat is Running**: The periodic task requires Celery Beat to be running
   ```bash
   celery -A tourbin beat --loglevel=info
   ```

2. **Monitor Logs**: Check logs for payment verification results
   ```
   Payment verification task completed. Verified: 2, Failed: 0, Skipped: 5
   ```

3. **Database Indexes**: The queries use `initiated_at` and `status` fields. Ensure these are indexed (already configured in Payment model).

## Benefits

1. **Automatic Recovery**: Payments are automatically verified even if callback fails
2. **User Experience**: Users don't lose their payment even if they close the browser
3. **Frontend Flexibility**: Frontend can manually check status or rely on automatic verification
4. **Reliability**: Redundant verification mechanisms ensure no payments are lost

