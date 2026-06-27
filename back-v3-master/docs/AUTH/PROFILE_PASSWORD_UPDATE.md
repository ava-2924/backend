# 🔐 Profile Password Update - Documentation

## Overview

Users can now set or change their password through the profile endpoint!

**Endpoint:** `PATCH /api/users/profile/`

---

## 🎯 Use Cases

### Use Case 1: OTP-Only User Wants to Add Password

**Scenario:** User registered with phone + OTP only, now wants to set a password for password login capability.

**Request:**
```json
PATCH /api/users/profile/
{
  "password": "MySecurePass123!"
}
```

**Result:** User can now login via:
- ✅ OTP (as before)
- ✅ Password (new capability!)

---

### Use Case 2: User Wants to Change Password

**Scenario:** User already has a password but wants to change it.

**Request:**
```json
PATCH /api/users/profile/
{
  "password": "MyNewPassword456!"
}
```

**Result:** Password updated, old password no longer works.

---

### Use Case 3: Update Profile & Set Password

**Scenario:** User wants to update multiple fields including setting a password.

**Request:**
```json
PATCH /api/users/profile/
{
  "username": "johndoe",
  "bio": "Travel enthusiast from Tehran",
  "password": "SecurePass123!",
  "preferences": {
    "theme": "dark",
    "language": "fa"
  }
}
```

**Result:** All fields updated, including password.

---

## 📝 Field Details

### Password Field Specifications

- **Type:** String
- **Required:** No (optional)
- **Write-only:** Yes (never returned in responses)
- **Validators:** Django's password validators
  - Minimum 8 characters
  - Not too common (e.g., "password123" rejected)
  - Not entirely numeric
  - Not too similar to username/phone

---

## 🧪 Testing in Swagger UI

### Step 1: Authenticate

1. Get access token (from login or registration)
2. Click "Authorize" button in Swagger
3. Enter: `Bearer YOUR_ACCESS_TOKEN`
4. Click "Authorize" then "Close"

### Step 2: Update Profile with Password

1. Go to `PATCH /api/users/profile/`
2. Click "Try it out"
3. Enter request body:

**Example 1 - Just password:**
```json
{
  "password": "MySecurePass123!"
}
```

**Example 2 - Password + other fields:**
```json
{
  "username": "johndoe",
  "bio": "Travel lover",
  "password": "SecurePass123!"
}
```

4. Click "Execute"

### Step 3: Verify Password Works

Try password login:
```json
POST /api/users/login/password/
{
  "login_id": "+989123456789",
  "password": "MySecurePass123!"
}
```

Should return JWT tokens! ✅

---

## ✅ Success Response

```json
{
  "id": 1,
  "phone_number": "+989123456789",
  "username": "johndoe",
  "bio": "Travel lover",
  "profile_image": null,
  "preferences": {},
  "is_verified": true
}
```

**Note:** Password is NOT returned in response (write-only field).

---

## ❌ Error Responses

### Weak Password

**Request:**
```json
{
  "password": "123"
}
```

**Response (400):**
```json
{
  "password": [
    "This password is too short. It must contain at least 8 characters.",
    "This password is too common.",
    "This password is entirely numeric."
  ]
}
```

### Common Password

**Request:**
```json
{
  "password": "password123"
}
```

**Response (400):**
```json
{
  "password": [
    "This password is too common."
  ]
}
```

---

## 🔐 Password Requirements

### Valid Passwords ✅
- `MySecurePass123!`
- `TravelLover2025`
- `Tehran@Home99`
- `iL0veTr@vel!ng`

### Invalid Passwords ❌
- `123` - Too short
- `password` - Too common
- `12345678` - Entirely numeric
- `abc` - Too short

---

## 📊 Complete Profile Update Flow

### Scenario: OTP User → Full Profile User

```
1. User registers via OTP
   ↓
   Phone: +989123456789
   Username: user_989123456789 (auto-generated)
   Password: None (passwordless)
   Bio: Empty
   
2. User updates profile
   PATCH /profile/
   {
     "username": "johndoe",
     "bio": "Travel enthusiast",
     "password": "SecurePass123!",
     "preferences": {"theme": "dark"}
   }
   ↓
   Phone: +989123456789
   Username: johndoe
   Password: Set ✅
   Bio: Travel enthusiast
   Preferences: {theme: dark}

3. User can now login with:
   - OTP (as before)
   - Password (new!)
```

---

## 🎯 API Examples

### cURL Examples

**Set password:**
```bash
curl -X PATCH http://localhost:8000/api/users/profile/ \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"password": "MySecurePass123!"}'
```

**Update profile + password:**
```bash
curl -X PATCH http://localhost:8000/api/users/profile/ \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "johndoe",
    "bio": "Travel enthusiast",
    "password": "SecurePass123!",
    "preferences": {"theme": "dark"}
  }'
```

### PowerShell Examples

**Set password:**
```powershell
$headers = @{
    "Authorization" = "Bearer YOUR_ACCESS_TOKEN"
    "Content-Type" = "application/json"
}

$body = @{
    password = "MySecurePass123!"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/api/users/profile/" `
  -Method PATCH `
  -Headers $headers `
  -Body $body
```

---

## 🔄 Workflow Integration

### Mobile App Example

```javascript
// User wants to set password after OTP registration
async function setPassword(accessToken, newPassword) {
  const response = await fetch('http://api.example.com/api/users/profile/', {
    method: 'PATCH',
    headers: {
      'Authorization': `Bearer ${accessToken}`,
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({
      password: newPassword
    })
  });
  
  const data = await response.json();
  
  if (response.ok) {
    console.log('Password set successfully!');
    // User can now use password login
  } else {
    console.log('Error:', data.password);
    // Show validation errors
  }
}
```

---

## 💡 Best Practices

### 1. Password Strength Indicator

Show users password strength in your UI:
```javascript
function checkPasswordStrength(password) {
  if (password.length < 8) return 'Too short';
  if (!/[A-Z]/.test(password)) return 'Add uppercase';
  if (!/[0-9]/.test(password)) return 'Add number';
  if (!/[^A-Za-z0-9]/.test(password)) return 'Add special char';
  return 'Strong';
}
```

### 2. Confirm Password

Always ask user to confirm password in UI:
```javascript
if (password !== confirmPassword) {
  alert('Passwords do not match');
  return;
}
```

### 3. Password Change Notification

After password change, notify user:
- Show success message
- Optionally send SMS confirmation
- Suggest re-login for security

---

## 🔒 Security Notes

### Password Storage
- ✅ Passwords are hashed using Django's default (PBKDF2)
- ✅ Never stored in plain text
- ✅ Never returned in API responses (write-only)

### Password Change Flow
1. User authenticated (has valid JWT)
2. User sends new password
3. Password validated
4. Password hashed
5. Old password overwritten
6. User remains logged in (JWT still valid)

### No Old Password Required?
**Current implementation:** Users can change password without providing old password.

**Why:** 
- User is already authenticated (has valid JWT)
- OTP users might not have old password
- Simpler UX

**If you want to require old password**, let me know and I can add that validation!

---

## 📋 Summary

### What You Can Update
- ✅ Username
- ✅ Bio
- ✅ Profile image
- ✅ Preferences
- ✅ **Password** (new!)

### What You Cannot Update
- ❌ Phone number (read-only)
- ❌ Is verified (read-only)
- ❌ User ID (read-only)

### Password Benefits
- ✅ OTP users can add password capability
- ✅ Password users can change password
- ✅ Enables password login
- ✅ Partial updates supported (send only password if needed)

---

**Status:** ✅ Ready to use  
**Endpoint:** `PATCH /api/users/profile/`  
**Field:** `password` (optional, write-only)  
**Validation:** Django password validators

