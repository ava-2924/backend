# 🚀 Quick Start - New Unified Authentication

## What's New?

✅ **One endpoint** instead of four  
✅ **OTP in response** (DEBUG mode only)  
✅ **2-minute OTP validity**  
✅ **Start & expire timestamps**  
✅ **Auto-detects new vs existing users**  

---

## 🎯 How to Test Right Now

### Step 1: Restart Django Server

```powershell
# Stop current server (Ctrl+C if running)
# Then restart:
python manage.py runserver
```

### Step 2: Open Swagger UI

Open in browser: **http://localhost:8000/**

### Step 3: Find the New Endpoint

Look for: **`POST /api/users/auth/phone/`**

---

## 📱 Test the New Flow

### Test 1: Request OTP

**In Swagger UI, click "Try it out" and enter:**

```json
{
  "phone_number": "+989123456789"
}
```

**Click "Execute"**

**Expected Response:**
```json
{
  "message": "OTP sent to your phone",
  "is_new_user": true,
  "otp_created_at": "2025-11-02T07:00:00.000000Z",
  "otp_expires_at": "2025-11-02T07:02:00.000000Z",
  "otp_code": "123456"  ← This is your OTP!
}
```

**Important Notes:**
- ✅ `otp_code` is shown in response (DEBUG mode only!)
- ✅ You have **2 minutes** to use this OTP
- ✅ `is_new_user: true` means this is a new account

---

### Test 2: Verify OTP

**Now enter both phone and OTP:**

```json
{
  "phone_number": "+989123456789",
  "otp": "123456"
}
```

**Click "Execute"**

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

**You're authenticated!** 🎉

---

### Test 3: Access Profile

**Copy the `access` token from above response**

1. **Click the "Authorize" button** (lock icon 🔒)
2. **Enter:** `Bearer YOUR_ACCESS_TOKEN`
3. **Click "Authorize"** then **"Close"**
4. **Go to:** `GET /api/users/profile/`
5. **Click "Try it out"** then **"Execute"**

**Expected Response:**
```json
{
  "id": 1,
  "phone_number": "+989123456789",
  "username": "user_989123456789",
  "bio": "",
  "profile_image": null,
  "preferences": {},
  "is_verified": true
}
```

---

## 🔑 Key Points

### OTP Code in Response (Development Only)

**When `DEBUG=True` (your .env file):**
```json
{
  "otp_code": "123456"  ← Visible in response
}
```

**When `DEBUG=False` (production):**
```json
{
  // No otp_code field - sent via SMS only
}
```

### OTP Validity

- **Duration:** 2 minutes (120 seconds)
- **Timestamps:** `otp_created_at` and `otp_expires_at` tell you exact times
- **After use:** OTP is automatically cleared

### User Detection

- **`is_new_user: true`** → First time authentication (registration)
- **`is_new_user: false`** → Existing user (login)

---

## 📋 Complete Flow Example

```
1. User enters: +989123456789
   ↓
2. System checks: New user? → Yes
   ↓
3. Creates user (inactive, unverified)
   ↓
4. Generates OTP: 123456
   ↓
5. Returns: OTP code + timestamps
   ↓
6. User enters OTP: 123456
   ↓
7. System verifies OTP
   ↓
8. Activates user, marks verified
   ↓
9. Returns: JWT tokens + profile
   ↓
10. User is authenticated! ✅
```

---

## 🎨 What Happened to Old Endpoints?

### Removed ❌
- `/api/users/register/request-otp/`
- `/api/users/register/complete/`
- `/api/users/login/otp/request/`
- `/api/users/login/otp/verify/`

### New ✅
- `/api/users/auth/phone/` (handles everything!)

### Kept ✅
- `/api/users/login/password/` (for password login)
- `/api/users/profile/` (get/update profile)

---

## 💡 Pro Tips

### Tip 1: Testing Different Scenarios

**New User:**
```json
{"phone_number": "+989111111111"}  // First time
```

**Existing User:**
```json
{"phone_number": "+989111111111"}  // Second time
```

Check `is_new_user` in response to see the difference!

### Tip 2: OTP Expiry Testing

Want to test expiry? Wait 2 minutes after requesting OTP, then try to verify. You'll get:
```json
{
  "error": "Invalid or expired OTP."
}
```

### Tip 3: Multiple OTP Requests

Request OTP multiple times for same phone? The latest OTP overwrites previous ones.

---

## 🐛 Troubleshooting

### Problem: "OTP code not in response"

**Check:** Is `DEBUG=True` in your `.env` file?

### Problem: "OTP expired"

**Solution:** OTP is valid for 2 minutes. Request a new one.

### Problem: "Phone already registered"

**For testing:** This shouldn't happen! New endpoint handles both new and existing users.

### Problem: "Authentication credentials not provided"

**When accessing profile:**
1. Make sure you got the `access` token
2. Click "Authorize" button
3. Enter: `Bearer YOUR_ACCESS_TOKEN` (include "Bearer ")

---

## ✅ Success Checklist

- [ ] Restarted Django server
- [ ] Opened Swagger UI
- [ ] Found `/api/users/auth/phone/` endpoint
- [ ] Requested OTP with phone number
- [ ] Saw OTP code in response
- [ ] Verified OTP successfully
- [ ] Got JWT tokens
- [ ] Can access profile with token

---

## 🎉 You're All Set!

The unified authentication system is working! You now have:

✅ **Simpler API** - One endpoint for everything  
✅ **Better DX** - OTP code in response for testing  
✅ **Modern UX** - Like WhatsApp, Telegram  
✅ **Timestamps** - Know exactly when OTP expires  

**Happy coding!** 🚀

---

**Need help?** Check:
- `UNIFIED_AUTH_API.md` - Complete API documentation
- `CHANGES_SUMMARY.md` - What changed
- Swagger UI - http://localhost:8000/

