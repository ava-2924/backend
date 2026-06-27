# 🚀 Unified Phone Authentication API

## Overview

The authentication system has been completely redesigned with a **single unified endpoint** that handles both registration and login automatically.

**Old system:** 4 endpoints (register request, register complete, login request, login verify)  
**New system:** 1 endpoint (`/api/users/auth/phone/`)

---

## 📍 Endpoint

### `POST /api/users/auth/phone/`

**Single endpoint for everything:**
- ✅ New user registration
- ✅ Existing user login
- ✅ OTP request
- ✅ OTP verification

---

## 🎯 How It Works

### **Step 1: Request OTP**

Send only `phone_number`:

```json
POST /api/users/auth/phone/
{
  "phone_number": "+989123456789"
}
```

**Response:**
```json
{
  "message": "OTP sent to your phone",
  "is_new_user": true,
  "otp_created_at": "2025-11-02T07:00:00Z",
  "otp_expires_at": "2025-11-02T07:02:00Z",
  "otp_code": "123456"
}
```

**Fields:**
- `is_new_user`: `true` if this is a new account, `false` if existing user
- `otp_created_at`: When the OTP was generated
- `otp_expires_at`: When the OTP will expire (2 minutes from creation)
- `otp_code`: **DEBUG MODE ONLY** - The actual OTP code (for development)

---

### **Step 2: Verify OTP**

Send `phone_number` + `otp`:

```json
POST /api/users/auth/phone/
{
  "phone_number": "+989123456789",
  "otp": "123456"
}
```

**Response:**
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

**Fields:**
- `is_new_user`: `true` if this was first-time authentication
- `access`: JWT access token (use for API requests)
- `refresh`: JWT refresh token (use to get new access token)
- `user`: Complete user profile

---

## ⏱️ OTP Details

- **Validity:** 2 minutes (120 seconds)
- **Length:** 6 digits
- **Format:** Numeric (000000 to 999999)
- **Returned in response:** Yes, but **only in DEBUG mode**

---

## 🔑 Key Features

### 1. **Auto-Detection**
- System automatically detects if phone number is new or existing
- No need to choose between "register" or "login"

### 2. **Unified Flow**
- Same endpoint for everyone
- Same steps regardless of account status

### 3. **Developer-Friendly**
- OTP code returned in response (DEBUG mode only)
- Start and expire timestamps for testing

### 4. **Secure**
- Production mode hides OTP code
- 2-minute expiry window
- OTP cleared after successful use

---

## 📋 Complete API Reference

### Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/users/auth/phone/` | POST | Unified authentication (request OTP or verify) |
| `/api/users/login/password/` | POST | Login with password |
| `/api/users/profile/` | GET, PATCH | Get/update profile |

### Removed Endpoints (Old System)

These endpoints have been **removed**:
- ❌ `/api/users/register/request-otp/`
- ❌ `/api/users/register/complete/`
- ❌ `/api/users/login/otp/request/`
- ❌ `/api/users/login/otp/verify/`

---

## 🧪 Testing Examples

### Example 1: New User Registration

**Step 1 - Request OTP:**
```bash
POST /api/users/auth/phone/
{
  "phone_number": "+989111111111"
}

Response:
{
  "message": "OTP sent to your phone",
  "is_new_user": true,  ← New account
  "otp_created_at": "2025-11-02T07:00:00Z",
  "otp_expires_at": "2025-11-02T07:02:00Z",
  "otp_code": "345678"
}
```

**Step 2 - Verify and Register:**
```bash
POST /api/users/auth/phone/
{
  "phone_number": "+989111111111",
  "otp": "345678"
}

Response:
{
  "message": "Authentication successful",
  "is_new_user": true,  ← First time login
  "access": "eyJ0eXAiOi...",
  "refresh": "eyJ0eXAiOi...",
  "user": {
    "id": 5,
    "phone_number": "+989111111111",
    "username": "user_989111111111",
    "is_verified": true
  }
}
```

---

### Example 2: Existing User Login

**Step 1 - Request OTP:**
```bash
POST /api/users/auth/phone/
{
  "phone_number": "+989123456789"
}

Response:
{
  "message": "OTP sent to your phone",
  "is_new_user": false,  ← Existing account
  "otp_created_at": "2025-11-02T07:05:00Z",
  "otp_expires_at": "2025-11-02T07:07:00Z",
  "otp_code": "789012"
}
```

**Step 2 - Verify and Login:**
```bash
POST /api/users/auth/phone/
{
  "phone_number": "+989123456789",
  "otp": "789012"
}

Response:
{
  "message": "Authentication successful",
  "is_new_user": false,  ← Returning user
  "access": "eyJ0eXAiOi...",
  "refresh": "eyJ0eXAiOi...",
  "user": {
    "id": 1,
    "phone_number": "+989123456789",
    "username": "johndoe",
    "bio": "Travel enthusiast",
    "is_verified": true
  }
}
```

---

## 🔐 Using JWT Tokens

After successful authentication, use the `access` token:

```bash
GET /api/users/profile/
Headers:
  Authorization: Bearer eyJ0eXAiOiJKV1QiLCJhbGc...
```

---

## ⚠️ Error Responses

### Invalid OTP
```json
{
  "error": "Invalid or expired OTP."
}
```

### Phone Not Found (when verifying)
```json
{
  "error": "Phone number not found. Please request OTP first."
}
```

### Invalid Phone Format
```json
{
  "phone_number": [
    "Enter a valid phone number."
  ]
}
```

---

## 🎨 User Experience Flow

```
User enters phone number
        ↓
System checks: New or existing?
        ↓
OTP sent (via SMS/Terminal)
        ↓
User enters OTP
        ↓
System verifies OTP
        ↓
If new: Create account ✅
If existing: Login ✅
        ↓
JWT tokens returned
        ↓
User authenticated
```

---

## 💡 Development Notes

### DEBUG Mode Behavior
When `DEBUG=True` in settings:
- ✅ OTP code included in response
- ✅ Timestamps in ISO format
- ✅ Detailed error messages

### Production Mode Behavior
When `DEBUG=False`:
- ❌ OTP code NOT in response
- ✅ OTP sent via SMS only
- ✅ Generic error messages

---

## 🚀 Migration Guide

### For Frontend Developers

**Old flow:**
```javascript
// Step 1: Choose register or login
if (isNewUser) {
  POST /api/users/register/request-otp/
  POST /api/users/register/complete/
} else {
  POST /api/users/login/otp/request/
  POST /api/users/login/otp/verify/
}
```

**New flow:**
```javascript
// Step 1: Request OTP (always)
POST /api/users/auth/phone/
{
  phone_number: phoneNumber
}

// Check response.is_new_user if you need to show different UI

// Step 2: Verify OTP (always)
POST /api/users/auth/phone/
{
  phone_number: phoneNumber,
  otp: otpCode
}

// Done! User is authenticated
```

---

## ✅ Benefits

1. **Simpler** - One endpoint instead of four
2. **Cleaner** - No need to distinguish register vs login
3. **Modern** - Like WhatsApp, Telegram, etc.
4. **Flexible** - Easy to add features later
5. **Developer-friendly** - OTP in response for testing

---

## 📞 Support

For issues or questions, check:
- Swagger UI: http://localhost:8000/#/users/users_auth_phone_create
- Test with: `python test_users_api.py` (if updated)

---

**Status:** ✅ Ready to use  
**OTP Validity:** 2 minutes  
**DEBUG Mode:** Returns OTP code in response  
**Production Mode:** OTP sent via SMS only

