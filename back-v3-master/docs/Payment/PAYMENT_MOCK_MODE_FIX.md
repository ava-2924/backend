# Payment API Network Error Fix

## Problem

When testing the payment API, you encountered this error:

```json
{
  "error": "Network error: HTTPSConnectionPool(host='sandbox.zarinpal.com', port=443): Max retries exceeded with url: /pg/v4/payment/request.json (Caused by NameResolutionError(\"<urllib3.connection.HTTPSConnection object at 0x7f6a41a4d0c0>: Failed to resolve 'sandbox.zarinpal.com' ([Errno -3] Temporary failure in name resolution)\"))",
  "payment_id": "PAY-5334FA5CF4A1"
}
```

This happens when:
- Your local environment cannot reach `sandbox.zarinpal.com` (network restrictions, DNS issues, or firewall blocking)
- You're testing without internet access
- Zarinpal API is blocked or unreachable from your network

## Solution

A **Mock Mode** has been added to the payment service that allows you to test the payment flow without making real API calls to Zarinpal.

## How to Enable Mock Mode

### Option 1: Set in `.env` file (Recommended)

Add this to your `.env` file in `tourbin-back-master` directory:

```env
# Enable mock mode for local testing
ZARINPAL_MOCK=True
ZARINPAL_MERCHANT_ID=00000000-0000-0000-0000-000000000000
ZARINPAL_SANDBOX=True
```

### Option 2: Set as environment variable

```bash
# Windows PowerShell
$env:ZARINPAL_MOCK="True"

# Linux/Mac
export ZARINPAL_MOCK=True
```

## What Mock Mode Does

When `ZARINPAL_MOCK=True`:

1. **Payment Initiation**: 
   - No real API calls to Zarinpal
   - Returns a fake `authority` code
   - Returns a mock `payment_url` that points to your callback URL

2. **Payment Verification**:
   - No real API calls to Zarinpal
   - Returns a fake `ref_id`
   - Simulates successful payment verification

3. **Full Payment Flow**:
   - You can test the complete payment flow locally
   - All payment records are created in the database
   - Order statuses are updated correctly

## Testing with Mock Mode

### 1. Initiate Payment

**Request:**
```json
POST /api/payment/initiate/
{
  "order_id": 3
}
```

**Response (Mock Mode):**
```json
{
  "payment_id": "PAY-5334FA5CF4A1",
  "authority": "A00000000000000000000000000000000ABC123",
  "payment_url": "http://localhost:8000/api/payment/verify/?authority=A00000000000000000000000000000000ABC123&Status=OK",
  "message": "Payment initiated successfully. Redirect user to payment_url."
}
```

### 2. Verify Payment

Use the `payment_url` from step 1 or manually call:

```
GET /api/payment/verify/?authority=A00000000000000000000000000000000ABC123&Status=OK
```

**Response:**
```json
{
  "message": "Payment verified successfully",
  "payment": {
    "payment_id": "PAY-5334FA5CF4A1",
    "status": "SUCCESS",
    "ref_id": "123456789",
    ...
  },
  "order": "ORD-001"
}
```

## Settings Reference

| Setting | Default | Description |
|---------|---------|-------------|
| `ZARINPAL_MOCK` | `False` | Enable mock mode (no real API calls) |
| `ZARINPAL_SANDBOX` | `True` | Use Zarinpal sandbox environment |
| `ZARINPAL_MERCHANT_ID` | `''` | Your Zarinpal merchant ID (not required in mock mode) |

## Error Messages

When network errors occur and mock mode is disabled, you'll see helpful error messages:

```json
{
  "error": "Network error: Cannot reach Zarinpal API (...). Please check your internet connection or enable ZARINPAL_MOCK=True in settings for local testing.",
  "error_type": "network_error",
  "suggestion": "Set ZARINPAL_MOCK=True in your .env file to enable mock mode for local testing"
}
```

## Production

**Important**: Always set `ZARINPAL_MOCK=False` in production to use real Zarinpal API!

```env
# Production .env
ZARINPAL_MOCK=False
ZARINPAL_SANDBOX=False
ZARINPAL_MERCHANT_ID=your_real_merchant_id
```

## Files Modified

1. `payment/services.py` - Added mock mode support
2. `tourbin/settings.py` - Added `ZARINPAL_MOCK` setting
3. `env.local.txt` - Added mock mode configuration example

## Next Steps

1. Add `ZARINPAL_MOCK=True` to your `.env` file
2. Restart your Django server
3. Test the payment API again - it should work now!



