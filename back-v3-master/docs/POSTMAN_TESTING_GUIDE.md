# 🚀 Postman Testing Guide for TourBin APIs

This comprehensive guide will help you test all TourBin APIs, especially session-based booking endpoints, using Postman.

## Table of Contents

1. [Initial Setup](#initial-setup)
2. [Authentication Flow](#authentication-flow)
3. [Session-Based Booking Testing](#session-based-booking-testing)
4. [Environment Variables](#environment-variables)
5. [Common Issues & Solutions](#common-issues--solutions)

---

## Initial Setup

### 1. Create a Postman Environment

1. Open Postman
2. Click **Environments** → **Create Environment**
3. Name it: `TourBin Local` or `TourBin Production`
4. Add these variables:

| Variable | Initial Value | Current Value |
|----------|--------------|---------------|
| `base_url` | `http://localhost:8000` | `http://localhost:8000` |
| `access_token` | (empty) | (empty) |
| `refresh_token` | (empty) | (empty) |
| `session_id` | (empty) | (empty) |

5. **Select the environment** from the dropdown in the top-right corner

### 2. Enable Cookie Handling

**IMPORTANT:** Session-based endpoints require cookies to work properly.

1. Go to **Settings** (gear icon) → **General**
2. Enable **"Automatically follow redirects"**
3. Go to **Settings** → **Privacy**
4. Ensure cookies are enabled

### 3. Create a Collection

1. Click **New** → **Collection**
2. Name it: `TourBin API Tests`
3. Organize requests into folders:
   - `Authentication`
   - `Session Booking`
   - `User Profile`
   - `Orders`

---

## Authentication Flow

### Step 1: Request OTP (Phone Authentication)

**Endpoint:** `POST {{base_url}}/api/users/auth/phone/`

**Headers:**
```
Content-Type: application/json
```

**Body (raw JSON):**
```json
{
  "phone_number": "+989123456789"
}
```

**Expected Response:**
```json
{
  "message": "OTP sent to your phone",
  "is_new_user": true,
  "otp_created_at": "2025-01-02T10:00:00Z",
  "otp_expires_at": "2025-01-02T10:02:00Z",
  "otp_code": "123456"
}
```

**Note:** In DEBUG mode, `otp_code` is returned in the response. Copy this value for the next step.

### Step 2: Verify OTP and Get Tokens

**Endpoint:** `POST {{base_url}}/api/users/auth/phone/`

**Headers:**
```
Content-Type: application/json
```

**Body (raw JSON):**
```json
{
  "phone_number": "+989123456789",
  "otp": "123456"
}
```

**Expected Response:**
```json
{
  "message": "Authentication successful",
  "is_new_user": true,
  "access": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "refresh": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "user": {
    "id": 1,
    "phone_number": "+989123456789",
    "username": "user_989123456789",
    "bio": "",
    "profile_image": null,
    "preferences": {},
    "is_verified": true
  }
}
```

**Automatically Save Tokens:**

Add this script to the **Tests** tab of this request:

```javascript
if (pm.response.code === 200) {
    const jsonData = pm.response.json();
    if (jsonData.access) {
        pm.environment.set("access_token", jsonData.access);
    }
    if (jsonData.refresh) {
        pm.environment.set("refresh_token", jsonData.refresh);
    }
}
```

### Step 3: Use Access Token in Requests

For authenticated endpoints, add this header:

**Headers:**
```
Authorization: Bearer {{access_token}}
Content-Type: application/json
```

---

## Session-Based Booking Testing

**CRITICAL:** Session endpoints use **Django sessions (cookies)**. Postman automatically handles cookies, but you need to ensure:

1. **Cookies are enabled** in Postman settings
2. **Same base URL** is used for all session requests
3. **No cookie clearing** between requests

### Booking Flow Overview

1. **Search Hotels** → Initializes session automatically
2. **Save Room Selection** → Stores room data in session
3. **Save Flight Selection** → Stores flight data in session
4. **Save Passenger Info** → Stores passenger data in session
5. **Get Booking Summary** → Retrieves all session data
6. **Create Order** → Creates order from session (requires auth)

---

### Step 1: Search Hotels (Session Initialization)

**Endpoint:** `POST {{base_url}}/api/tour/search/hotels/`

**Headers:**
```
Content-Type: application/json
```

**Body (raw JSON):**
```json
{
  "origin": "تهران",
  "destination": "استانبول",
  "departure_date": "1404-09-22",
  "rooms": [
    {
      "adults": 2,
      "children": [
        {
          "age": 5
        }
      ]
    }
  ]
}
```

**Expected Response:**
- Hotel search results
- **Session cookie automatically set** (`tourbin_booking_session`)

**Verify Session Cookie:**

Add this to **Tests** tab:
```javascript
const cookies = pm.cookies.all();
const sessionCookie = cookies.find(c => c.name === 'tourbin_booking_session');
if (sessionCookie) {
    console.log('Session cookie set:', sessionCookie.value);
    pm.environment.set("session_id", sessionCookie.value);
} else {
    console.log('WARNING: Session cookie not found!');
}
```

---

### Step 2: Save Room Selection

**Endpoint:** `POST {{base_url}}/api/tour/booking/session/room/save/`

**Headers:**
```
Content-Type: application/json
```

**Body (raw JSON):**
```json
{
  "hotel_option_id": 7,
  "package_id": 4,
  "departure_id": 8,
  "room_types": [
    {
      "name": "اتاق استاندارد دو نفره",
      "bed_configuration": "2",
      "count": 2,
      "hotel_option_room_type_id": 11
    }
  ],
  "total_price": 360,
  "message": "3 بزرگسال (قیمت پایه هر بزرگسال در هر شب: 120 تومان × 3 بزرگسال = 360 تومان)",
  "hotel_name": "Hotel Name"
}
```

**Expected Response:**
```json
{
  "message": "Room selection saved",
  "step": "room_selected"
}
```

**Note:** The session cookie from Step 1 is automatically sent with this request.

---

### Step 3: Save Flight Selection

**Endpoint:** `POST {{base_url}}/api/tour/booking/session/flight/save/`

**Headers:**
```
Content-Type: application/json
```

**Body (raw JSON):**
```json
{
  "flight_option_ids": [5]
}
```

**Note:** `package_id` and `departure_id` are automatically retrieved from the room selection in the session.

**Expected Response:**
```json
{
  "message": "Flight selection saved",
  "step": "flight_selected"
}
```

---

### Step 4: Save Passenger Info

**Endpoint:** `POST {{base_url}}/api/tour/booking/session/passenger/save/`

**Headers:**
```
Content-Type: application/json
```

**Body (raw JSON):**
```json
{
  "passengers": [
    {
      "first_name_en": "John",
      "last_name_en": "Doe",
      "first_name_fa": "جواد",
      "last_name_fa": "احمدی",
      "date_of_birth": "1990-01-01",
      "gender": "MALE",
      "country_of_birth": "Iran",
      "passport_number": "A12345678",
      "passport_expiry_date": "2030-01-01",
      "passport_issuing_country": "Iran",
      "national_id_number": "1234567890"
    }
  ]
}
```

**Expected Response:**
```json
{
  "message": "Passenger information saved",
  "step": "passenger_info"
}
```

---

### Step 5: Get Booking Summary

**Endpoint:** `GET {{base_url}}/api/tour/booking/session/summary/`

**Headers:**
```
Content-Type: application/json
```

**No body required** (GET request)

**Expected Response:**
```json
{
  "step": "passenger_info",
  "search_params": {
    "origin": "تهران",
    "destination": "استانبول",
    "departure_date": "1404-09-22",
    "rooms": [
      {
        "adults": 2,
        "children": [
          {
            "age": 5
          }
        ]
      }
    ]
  },
  "room": {
    "hotel_option_id": 7,
    "package_id": 4,
    "departure_id": 8,
    "room_types": [
      {
        "name": "اتاق استاندارد دو نفره",
        "bed_configuration": "2",
        "count": 2,
        "hotel_option_room_type_id": 11
      }
    ],
    "total_price": 360,
    "message": "..."
  },
  "flight": {
    "flight_option_ids": [5],
    "package_id": 4,
    "departure_id": 8
  },
  "passenger": {
    "passengers": [
      {
        "first_name_en": "John",
        "last_name_en": "Doe",
        ...
      }
    ]
  },
  "is_complete": true,
  "missing_steps": [],
  "passenger_page_expired": false,
  "remaining_time": null
}
```

**Use this endpoint to verify all session data before creating an order.**

---

### Step 6: Create Order (Requires Authentication)

**Endpoint:** `POST {{base_url}}/api/order/create/`

**Headers:**
```
Authorization: Bearer {{access_token}}
Content-Type: application/json
```

**Body (raw JSON):**

Extract data from the summary endpoint response:

```json
{
  "package_id": 4,
  "departure_id": 8,
  "hotel_option_id": 7,
  "flight_option_ids": [5],
  "rooms": [
    {
      "adults": 2,
      "children": [
        {
          "age": 5
        }
      ]
    }
  ],
  "passengers": [
    {
      "first_name_en": "John",
      "last_name_en": "Doe",
      "first_name_fa": "جواد",
      "last_name_fa": "احمدی",
      "date_of_birth": "1990-01-01",
      "gender": "MALE",
      "country_of_birth": "Iran",
      "passport_number": "A12345678",
      "passport_expiry_date": "2030-01-01",
      "passport_issuing_country": "Iran",
      "national_id_number": "1234567890"
    }
  ],
  "phone_number": "09123456789",
  "emergency_contact": {
    "name": "Jane Doe",
    "phone": "09123456780"
  },
  "notes": "Special requests",
  "customer_type": "INDIVIDUAL"
}
```

**Expected Response:**
```json
{
  "id": 123,
  "order_number": "ORD-12345",
  "status": "PENDING",
  ...
}
```

**Note:** After successful order creation, the session is automatically cleared.

---

## Environment Variables

### Using Variables in Postman

1. **Base URL:** Use `{{base_url}}` in all requests
2. **Tokens:** Use `{{access_token}}` in Authorization headers
3. **Session ID:** Use `{{session_id}}` for debugging (optional)

### Example Request URL:
```
POST {{base_url}}/api/tour/search/hotels/
```

### Example Authorization Header:
```
Authorization: Bearer {{access_token}}
```

---

## Postman Collection Setup

### Create a Pre-request Script (Collection Level)

Go to your collection → **Pre-request Script** tab:

```javascript
// Ensure base_url is set
if (!pm.environment.get("base_url")) {
    pm.environment.set("base_url", "http://localhost:8000");
}

// Log current environment
console.log("Base URL:", pm.environment.get("base_url"));
console.log("Access Token:", pm.environment.get("access_token") ? "Set" : "Not set");
```

### Create a Test Script (Collection Level)

Go to your collection → **Tests** tab:

```javascript
// Global error handling
if (pm.response.code >= 400) {
    console.log("Error Response:", pm.response.text());
}

// Log response time
console.log("Response Time:", pm.response.responseTime + "ms");
```

---

## Complete Testing Workflow

### Workflow 1: Full Booking Flow

1. ✅ **Authenticate** → Get access token
2. ✅ **Search Hotels** → Initialize session
3. ✅ **Save Room** → Store room selection
4. ✅ **Save Flight** → Store flight selection
5. ✅ **Save Passenger** → Store passenger info
6. ✅ **Get Summary** → Verify all data
7. ✅ **Create Order** → Complete booking

### Workflow 2: Session Persistence Test

1. ✅ **Search Hotels** → Initialize session
2. ✅ **Save Room** → Store room selection
3. ✅ **Close Postman** (or wait 20 minutes)
4. ✅ **Reopen Postman** → Use same base URL
5. ✅ **Get Summary** → Verify session still exists (if within 20 minutes)

### Workflow 3: Error Handling

1. ✅ **Try to save room without session** → Should fail
2. ✅ **Try to create order without auth** → Should fail
3. ✅ **Try to create order with incomplete session** → Should fail

---

## Common Issues & Solutions

### Issue 1: Session Cookie Not Being Sent

**Symptoms:**
- Session data not persisting
- "Session not found" errors

**Solutions:**
1. Check Postman settings → Privacy → Cookies enabled
2. Ensure you're using the same base URL for all requests
3. Check if cookies are being set (View → Show Postman Console)
4. Verify `CORS_ALLOW_CREDENTIALS = True` in Django settings

### Issue 2: 401 Unauthorized Errors

**Symptoms:**
- "Authentication credentials not provided"
- Token expired errors

**Solutions:**
1. Verify access token is set in environment
2. Check Authorization header format: `Bearer {{access_token}}`
3. Refresh token if expired (see Token Refresh below)

### Issue 3: Session Expired

**Symptoms:**
- "Session expired" or "Session not found"
- 20 minutes of inactivity

**Solutions:**
1. Sessions expire after 20 minutes of inactivity
2. Re-initialize session by calling hotel search endpoint
3. Check session expiration in Django admin: `/admin/sessions/session/`

### Issue 4: CORS Errors

**Symptoms:**
- "CORS policy" errors in console
- Requests blocked by browser

**Solutions:**
1. Ensure `CORS_ALLOW_CREDENTIALS = True` in Django settings
2. Add your Postman origin to `CORS_ALLOWED_ORIGINS`
3. For local testing, use `CORS_ALLOW_ALL_ORIGINS = True` (development only)

---

## Token Refresh

If your access token expires, refresh it:

**Endpoint:** `POST {{base_url}}/api/users/token/refresh/`

**Headers:**
```
Content-Type: application/json
```

**Body (raw JSON):**
```json
{
  "refresh": "{{refresh_token}}"
}
```

**Expected Response:**
```json
{
  "access": "eyJ0eXAiOiJKV1QiLCJhbGc..."
}
```

**Auto-save script (Tests tab):**
```javascript
if (pm.response.code === 200) {
    const jsonData = pm.response.json();
    if (jsonData.access) {
        pm.environment.set("access_token", jsonData.access);
        console.log("Access token refreshed");
    }
}
```

---

## Additional Endpoints

### Get User Profile

**Endpoint:** `GET {{base_url}}/api/users/profile/`

**Headers:**
```
Authorization: Bearer {{access_token}}
Content-Type: application/json
```

### Update User Profile

**Endpoint:** `PATCH {{base_url}}/api/users/profile/`

**Headers:**
```
Authorization: Bearer {{access_token}}
Content-Type: application/json
```

**Body (raw JSON):**
```json
{
  "bio": "Updated bio",
  "preferences": {
    "language": "en"
  }
}
```

### Get Hotel Rooms

**Endpoint:** `POST {{base_url}}/api/tour/hotels/rooms/`

**Headers:**
```
Content-Type: application/json
```

**Body (raw JSON):**
```json
{
  "hotel_option_id": 7,
  "package_id": 4,
  "departure_id": 8
}
```

### Get Flight Options

**Endpoint:** `POST {{base_url}}/api/tour/flight-options/`

**Headers:**
```
Content-Type: application/json
```

**Body (raw JSON):**
```json
{
  "package_id": 4,
  "departure_id": 8
}
```

---

## Tips & Best Practices

### ✅ DO:

1. **Use environment variables** for base URL and tokens
2. **Save tokens automatically** using Tests scripts
3. **Verify session cookies** after each session request
4. **Check response status codes** before proceeding
5. **Use the summary endpoint** before creating orders
6. **Test error scenarios** (missing data, expired sessions, etc.)

### ❌ DON'T:

1. **Don't hardcode URLs** - use environment variables
2. **Don't clear cookies** between session requests
3. **Don't skip authentication** for protected endpoints
4. **Don't ignore error responses** - check the error messages
5. **Don't create orders** without verifying session data first

---

## Debugging

### View Cookies in Postman

1. Click **Cookies** link below the URL bar
2. Select your domain (e.g., `localhost`)
3. View all cookies, including `tourbin_booking_session`

### View Request/Response Details

1. Open **Postman Console** (View → Show Postman Console)
2. See full request headers, body, and response
3. Check for cookie-related issues

### Check Session in Django Admin

1. Go to `http://localhost:8000/admin/sessions/session/`
2. View all active sessions
3. Check session data and expiration times

---

## Quick Reference

### Base URLs

- **Local:** `http://localhost:8000`
- **Production:** `https://v2.tourbin.ai` (if configured)

### Session Cookie Name

- `tourbin_booking_session`

### Session Expiration

- **20 minutes** of inactivity

### Token Expiration

- **Access Token:** 45 minutes
- **Refresh Token:** 1 day

---

## Summary

This guide covers:

✅ **Authentication** - Phone OTP and JWT tokens  
✅ **Session Management** - Cookie-based booking sessions  
✅ **Complete Booking Flow** - From search to order creation  
✅ **Error Handling** - Common issues and solutions  
✅ **Best Practices** - Tips for effective testing  

**Next Steps:**

1. Import this guide into your Postman collection
2. Set up environment variables
3. Test the authentication flow
4. Test the complete booking flow
5. Experiment with error scenarios

**Need Help?**

- Check Django admin for session data
- Review Postman Console for request/response details
- Verify Django settings (CORS, session configuration)
- Check API documentation at `http://localhost:8000/api/docs/`

---

**Last Updated:** 2025-01-02  
**API Version:** 1.0

