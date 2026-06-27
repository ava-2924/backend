# Payment App - Zarinpal Integration

This app handles payment processing using Zarinpal payment gateway (Iranian payment system).

## Features

- ✅ Zarinpal payment gateway integration (Sandbox & Production)
- ✅ Automatic payment creation when order status changes to "CONFIRMED"
- ✅ Payment initiation API
- ✅ Payment verification API
- ✅ Payment history for users
- ✅ Complete payment tracking and status management

## Setup

### 1. Environment Variables

Add these to your `.env` file:

```env
# Zarinpal Configuration
ZARINPAL_MERCHANT_ID=your_merchant_id_here
ZARINPAL_SANDBOX=True  # Set to False for production
```

### 2. Get Zarinpal Sandbox Merchant ID

1. Go to [Zarinpal Sandbox](https://sandbox.zarinpal.com/)
2. Register/login to get your sandbox merchant ID
3. Use this merchant ID in your `.env` file

**Note:** For sandbox testing, you can use the test merchant ID: `00000000-0000-0000-0000-000000000000`

### 3. Run Migrations

```bash
python manage.py makemigrations payment
python manage.py migrate payment
```

## API Endpoints

### 1. Initiate Payment

**POST** `/api/payment/initiate/`

Initiate a payment for an order.

**Request Body:**
```json
{
  "order_id": 1,
  "callback_url": "https://yourapp.com/payment/callback"  // Optional
}
```

**Response:**
```json
{
  "payment_id": "PAY-ABC123DEF456",
  "authority": "A000000000000000000000000000000000000000",
  "payment_url": "https://sandbox.zarinpal.com/pg/StartPay/A000000000000000000000000000000000000000?gateway=ZarinGate",
  "message": "Payment initiated successfully. Redirect user to payment_url."
}
```

**Requirements:**
- Order must belong to authenticated user
- Order status must be `CONFIRMED`
- Order payment_status must be `PENDING`

### 2. Verify Payment

**GET** `/api/payment/verify/?authority=A000000000000000000000000000000000000000&Status=OK`

Verify payment after user returns from Zarinpal.

**Query Parameters:**
- `authority`: Authority code from Zarinpal callback
- `Status`: Status from Zarinpal (OK, NOK, etc.)

**Response:**
```json
{
  "message": "Payment verified successfully",
  "payment": {
    "payment_id": "PAY-ABC123DEF456",
    "status": "SUCCESS",
    "ref_id": "123456789",
    "amount": "100000.00",
    ...
  },
  "order": "ORD-001"
}
```

### 3. List Payments

**GET** `/api/payment/list/`

Get all payments for authenticated user.

**Response:**
```json
[
  {
    "payment_id": "PAY-ABC123DEF456",
    "order": 1,
    "amount": "100000.00",
    "status": "SUCCESS",
    "authority": "A000000000000000000000000000000000000000",
    "ref_id": "123456789",
    ...
  }
]
```

### 4. Payment Details

**GET** `/api/payment/{payment_id}/`

Get details of a specific payment.

## Payment Flow

1. **Order Created** → Order status: `PENDING`
2. **Order Confirmed** → Order status: `CONFIRMED`, payment_status: `PENDING`
   - Signal automatically creates a Payment record
3. **Initiate Payment** → Call `/api/payment/initiate/` with order_id
   - Returns `payment_url` to redirect user
4. **User Pays** → User redirected to Zarinpal, completes payment
5. **Callback** → Zarinpal redirects back with `authority` and `Status`
6. **Verify Payment** → Call `/api/payment/verify/` with authority
   - Payment status updated to `SUCCESS`
   - Order payment_status updated to `PAID`
   - Order status updated to `PAID`

## Payment Statuses

- `PENDING`: Payment created, not yet initiated
- `INITIATED`: Payment initiated with Zarinpal, waiting for user
- `PROCESSING`: Payment being processed
- `SUCCESS`: Payment completed successfully
- `FAILED`: Payment failed
- `CANCELLED`: Payment cancelled
- `REFUNDED`: Payment refunded

## Sandbox Testing

For sandbox testing, use these test cards:

- **Success Card:** `6037-9971-1234-5678` (any CVV, any expiry)
- **Failed Card:** Any other card number

## Frontend Integration Example

```javascript
// 1. Initiate payment
const response = await fetch('/api/payment/initiate/', {
  method: 'POST',
  headers: {
    'Authorization': `Bearer ${token}`,
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({
    order_id: orderId
  })
});

const data = await response.json();

// 2. Redirect user to payment URL
if (data.payment_url) {
  window.location.href = data.payment_url;
}

// 3. After callback, verify payment
const urlParams = new URLSearchParams(window.location.search);
const authority = urlParams.get('authority');
const status = urlParams.get('Status');

if (authority) {
  const verifyResponse = await fetch(`/api/payment/verify/?authority=${authority}&Status=${status}`, {
    headers: {
      'Authorization': `Bearer ${token}`
    }
  });
  
  const verifyData = await verifyResponse.json();
  // Handle success/failure
}
```

## Admin

Payments can be managed in Django admin at `/admin/payment/payment/`

## Notes

- Amounts are in **Toman** (IRR / 10)
- Minimum payment amount: 1000 Toman
- Payment records are automatically created when order status changes to `CONFIRMED`
- Only one active payment per order is allowed

