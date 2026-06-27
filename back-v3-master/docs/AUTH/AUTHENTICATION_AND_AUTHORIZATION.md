# Authentication and Authorization Guide

This document explains the complete authentication and authorization system used in the TourBin API.

## Table of Contents

1. [Overview](#overview)
2. [Authentication Methods](#authentication-methods)
3. [JWT Tokens](#jwt-tokens)
4. [Token Refresh](#token-refresh)
5. [Authorization](#authorization)
6. [API Usage Examples](#api-usage-examples)
7. [Token Lifecycle](#token-lifecycle)
8. [Security Best Practices](#security-best-practices)
9. [Troubleshooting](#troubleshooting)

---

## Overview

The TourBin API uses **JWT (JSON Web Tokens)** for authentication. The system supports two authentication methods:

1. **Phone-based OTP Authentication** (Primary method)
2. **Password Authentication** (For users who set a password)

Both methods return JWT tokens that must be included in subsequent API requests.

---

## Authentication Methods

### 1. Phone-based OTP Authentication

This is the primary authentication method. It handles both **registration** and **login** in a unified flow.

#### Endpoint
```
POST /api/users/auth/phone/
```

#### Step 1: Request OTP

**Request:**
```json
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
  "otp_code": "123456"  // Only in DEBUG mode
}
```

**Notes:**
- OTP is valid for **2 minutes**
- If user doesn't exist, a new account is created automatically
- `is_new_user` indicates if this is a first-time registration
- In DEBUG mode, OTP code is returned in response (for development)

#### Step 2: Verify OTP and Authenticate

**Request:**
```json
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

**Notes:**
- On first verification, user account is activated and verified
- JWT tokens are returned for authenticated requests
- User profile data is included in response

---

### 2. Password Authentication

For users who have set a password, they can login using username/phone/email + password.

#### Endpoint
```
POST /api/users/login/password/
```

#### Request
```json
{
  "login_id": "+989123456789",  // Can be phone, email, or username
  "password": "MySecurePassword123!"
}
```

#### Response
```json
{
  "refresh": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "access": "eyJ0eXAiOiJKV1QiLCJhbGc...",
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

**Requirements:**
- User must be verified (`is_verified: true`)
- User must have a password set
- `login_id` can be phone number, email, or username

---

## JWT Tokens

### Token Types

The API returns two types of JWT tokens:

1. **Access Token** (`access`)
   - Used for authenticated API requests
   - Expires in **45 minutes** (default)
   - Must be included in `Authorization` header

2. **Refresh Token** (`refresh`)
   - Used to obtain new access tokens
   - Expires in **1 day** (default)
   - Should be stored securely

### Token Configuration

Current JWT settings (in `settings.py`):
```python
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=45),  # Access token expires in 45 minutes
    'REFRESH_TOKEN_LIFETIME': timedelta(days=1),    # Refresh token expires in 1 day
    'ROTATE_REFRESH_TOKENS': False,                 # Token rotation disabled
    'BLACKLIST_AFTER_ROTATION': False,
    'ALGORITHM': 'HS256',
    'AUTH_HEADER_TYPES': ('Bearer',),
}
```

### Using Access Tokens

Include the access token in the `Authorization` header for authenticated requests:

```http
Authorization: Bearer eyJ0eXAiOiJKV1QiLCJhbGc...
```

**Example with cURL:**
```bash
curl -X GET http://localhost:8000/api/users/profile/ \
  -H "Authorization: Bearer eyJ0eXAiOiJKV1QiLCJhbGc..."
```

**Example with JavaScript (fetch):**
```javascript
fetch('http://localhost:8000/api/users/profile/', {
  method: 'GET',
  headers: {
    'Authorization': `Bearer ${accessToken}`,
    'Content-Type': 'application/json'
  }
})
```

---

## Token Refresh

When an access token expires, you need to refresh it using the refresh token.

### Endpoint
```
POST /api/users/token/refresh/
```

### Request
```json
{
  "refresh": "eyJ0eXAiOiJKV1QiLCJhbGc..."
}
```

### Response
```json
{
  "access": "eyJ0eXAiOiJKV1QiLCJhbGc..."
}
```

**Notes:**
- Only returns new access token (refresh token rotation is disabled by default)
- If `ROTATE_REFRESH_TOKENS` is enabled, a new refresh token will also be returned
- Refresh token must be valid and not expired
- Store the new access token and use it for subsequent requests

### Example Usage

**cURL:**
```bash
curl -X POST http://localhost:8000/api/users/token/refresh/ \
  -H "Content-Type: application/json" \
  -d '{"refresh": "eyJ0eXAiOiJKV1QiLCJhbGc..."}'
```

**JavaScript:**
```javascript
async function refreshAccessToken(refreshToken) {
  const response = await fetch('http://localhost:8000/api/users/token/refresh/', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({
      refresh: refreshToken
    })
  });
  
  const data = await response.json();
  return data.access;  // New access token
}
```

### Frontend Token Refresh Flow

**Recommended approach:**

1. **Store tokens securely:**
   - Access token: In memory or secure storage
   - Refresh token: In secure storage (httpOnly cookie or secure storage)

2. **Intercept API requests:**
   - Check if access token is expired before making request
   - If expired, refresh token automatically
   - Retry original request with new access token

3. **Handle refresh failures:**
   - If refresh token is expired, redirect to login
   - Clear stored tokens
   - Show appropriate message to user

**Example React Hook:**
```javascript
import { useState, useEffect } from 'react';

function useAuth() {
  const [accessToken, setAccessToken] = useState(null);
  const [refreshToken, setRefreshToken] = useState(null);

  // Refresh access token when it expires
  const refreshAccessToken = async () => {
    if (!refreshToken) {
      // Redirect to login
      return null;
    }

    try {
      const response = await fetch('/api/users/token/refresh/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh: refreshToken })
      });

      if (response.ok) {
        const data = await response.json();
        setAccessToken(data.access);
        return data.access;
      } else {
        // Refresh token expired, redirect to login
        setAccessToken(null);
        setRefreshToken(null);
        return null;
      }
    } catch (error) {
      console.error('Token refresh failed:', error);
      return null;
    }
  };

  // Make authenticated request with auto-refresh
  const authenticatedFetch = async (url, options = {}) => {
    let token = accessToken;

    // Check if token is expired (you can decode JWT to check expiry)
    // For simplicity, try request first and refresh on 401

    const response = await fetch(url, {
      ...options,
      headers: {
        ...options.headers,
        'Authorization': `Bearer ${token}`
      }
    });

    // If 401, try refreshing token
    if (response.status === 401) {
      const newToken = await refreshAccessToken();
      if (newToken) {
        // Retry request with new token
        return fetch(url, {
          ...options,
          headers: {
            ...options.headers,
            'Authorization': `Bearer ${newToken}`
          }
        });
      }
    }

    return response;
  };

  return { accessToken, refreshToken, authenticatedFetch, refreshAccessToken };
}
```

---

## Authorization

Authorization determines what authenticated users can do. The API uses Django REST Framework permissions.

### Permission Classes

#### 1. `AllowAny`
- No authentication required
- Used for public endpoints (login, registration, token refresh)

**Example:**
```python
class PasswordLoginView(APIView):
    permission_classes = [AllowAny]
    # Anyone can access this endpoint
```

#### 2. `IsAuthenticated`
- User must be authenticated (valid JWT access token)
- Used for protected endpoints (profile, orders, payments)

**Example:**
```python
class ProfileView(APIView):
    permission_classes = [IsAuthenticated]
    # Only authenticated users can access
```

#### 3. `IsOwner` (Custom Permission)
- User can only access their own resources
- Used for user-specific operations

**Example:**
```python
class ProfileView(APIView):
    permission_classes = [IsAuthenticated, IsOwner]
    # User can only access their own profile
```

### How Authorization Works

1. **Request arrives** with JWT token in `Authorization` header
2. **JWT Authentication** validates the token and extracts user information
3. **Permission classes** check if user has required permissions
4. **Request is processed** if authorized, otherwise returns 401/403

### Authorization Flow Diagram

```
┌─────────┐
│ Client  │
└────┬────┘
     │ 1. Request with JWT token
     ▼
┌─────────────────────┐
│ JWT Authentication  │
│ - Validates token   │
│ - Extracts user     │
└────┬────────────────┘
     │ 2. User object
     ▼
┌─────────────────────┐
│ Permission Classes  │
│ - IsAuthenticated?  │
│ - IsOwner?          │
└────┬────────────────┘
     │ 3. Permission granted?
     ▼
┌─────────────────────┐
│   View Handler      │
│   Process request   │
└─────────────────────┘
```

---

## API Usage Examples

### Complete Authentication Flow

#### 1. Register/Login with Phone OTP

```bash
# Step 1: Request OTP
curl -X POST http://localhost:8000/api/users/auth/phone/ \
  -H "Content-Type: application/json" \
  -d '{"phone_number": "+989123456789"}'

# Step 2: Verify OTP (use OTP from SMS or response)
curl -X POST http://localhost:8000/api/users/auth/phone/ \
  -H "Content-Type: application/json" \
  -d '{
    "phone_number": "+989123456789",
    "otp": "123456"
  }'

# Response contains access and refresh tokens
```

#### 2. Login with Password

```bash
curl -X POST http://localhost:8000/api/users/login/password/ \
  -H "Content-Type: application/json" \
  -d '{
    "login_id": "+989123456789",
    "password": "MyPassword123!"
  }'
```

#### 3. Refresh Access Token

```bash
curl -X POST http://localhost:8000/api/users/token/refresh/ \
  -H "Content-Type: application/json" \
  -d '{"refresh": "YOUR_REFRESH_TOKEN"}'
```

#### 4. Access Protected Endpoint

```bash
curl -X GET http://localhost:8000/api/users/profile/ \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json"
```

#### 5. Update Profile

```bash
curl -X PATCH http://localhost:8000/api/users/profile/ \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "bio": "Travel enthusiast",
    "username": "traveler123"
  }'
```

---

## Token Lifecycle

### Token Expiration Timeline

```
┌─────────────────────────────────────────────────────────────┐
│                    Token Lifecycle                          │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  Login/Register                                             │
│  ┌──────────────┐                                           │
│  │ Get Tokens   │                                           │
│  └──────┬───────┘                                           │
│         │                                                    │
│         ├─── Access Token (45 min)                          │
│         └─── Refresh Token (1 day)                          │
│                                                              │
│  ┌──────────────────────────────────────┐                   │
│  │ Access Token Valid (0-45 min)        │                   │
│  │ - Use for API requests               │                   │
│  └──────────────────────────────────────┘                   │
│                                                              │
│  ┌──────────────────────────────────────┐                   │
│  │ Access Token Expired (>45 min)       │                   │
│  │ - Use refresh token to get new one   │                   │
│  └──────────────────────────────────────┘                   │
│                                                              │
│  ┌──────────────────────────────────────┐                   │
│  │ Refresh Token Valid (0-1 day)        │                   │
│  │ - Can refresh access tokens           │                   │
│  └──────────────────────────────────────┘                   │
│                                                              │
│  ┌──────────────────────────────────────┐                   │
│  │ Refresh Token Expired (>1 day)       │                   │
│  │ - User must login again               │                   │
│  └──────────────────────────────────────┘                   │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

### Token States

1. **Valid Access Token**
   - Can make authenticated API requests
   - Include in `Authorization: Bearer <token>` header

2. **Expired Access Token**
   - API returns `401 Unauthorized`
   - Use refresh token to get new access token

3. **Valid Refresh Token**
   - Can refresh access token
   - Use `/api/users/token/refresh/` endpoint

4. **Expired Refresh Token**
   - Cannot refresh access token
   - User must authenticate again (login/register)

---

## Security Best Practices

### For Frontend Developers

1. **Token Storage**
   - ✅ Store tokens in secure storage (httpOnly cookies, secure localStorage)
   - ❌ Don't store tokens in plain localStorage (XSS vulnerable)
   - ❌ Don't log tokens in console

2. **Token Transmission**
   - ✅ Always use HTTPS in production
   - ✅ Include tokens only in `Authorization` header
   - ❌ Don't include tokens in URL parameters

3. **Token Refresh**
   - ✅ Implement automatic token refresh before expiration
   - ✅ Handle refresh failures gracefully
   - ✅ Clear tokens on logout

4. **Error Handling**
   - ✅ Handle 401 (Unauthorized) by refreshing token
   - ✅ Handle 403 (Forbidden) by showing appropriate message
   - ✅ Redirect to login when refresh token expires

### For Backend Developers

1. **Token Configuration**
   - ✅ Set appropriate token lifetimes
   - ✅ Enable token rotation in production
   - ✅ Use strong secret keys

2. **Validation**
   - ✅ Validate all tokens on every request
   - ✅ Check token expiration
   - ✅ Verify token signature

3. **Security Headers**
   - ✅ Use HTTPS only in production
   - ✅ Set secure cookie flags
   - ✅ Implement CORS properly

---

## Troubleshooting

### Common Issues

#### 1. "Token expired" (401 Unauthorized)

**Cause:** Access token has expired (after 45 minutes)

**Solution:**
```bash
# Refresh the access token
curl -X POST http://localhost:8000/api/users/token/refresh/ \
  -H "Content-Type: application/json" \
  -d '{"refresh": "YOUR_REFRESH_TOKEN"}'
```

#### 2. "Invalid token" (401 Unauthorized)

**Possible causes:**
- Token is malformed
- Token signature is invalid
- Token has been tampered with

**Solution:**
- Get new tokens by logging in again
- Check token format (should be JWT string)

#### 3. "Invalid or expired refresh token"

**Cause:** Refresh token has expired (after 1 day) or is invalid

**Solution:**
- User must authenticate again (login/register)
- Get new tokens from authentication endpoint

#### 4. "Authentication credentials were not provided"

**Cause:** Missing `Authorization` header

**Solution:**
- Include `Authorization: Bearer <access_token>` header in request
- Check that token is being sent correctly

#### 5. "Forbidden" (403)

**Cause:** User doesn't have required permissions

**Solution:**
- Check if user is authenticated
- Verify user has required permissions
- Check if `IsOwner` permission is blocking access

### Debugging Tips

1. **Decode JWT Token** (for debugging only)
   - Use [jwt.io](https://jwt.io) to decode and inspect token
   - Check expiration time (`exp` claim)
   - Verify user ID (`user_id` claim)

2. **Check Token Expiration**
   ```python
   from rest_framework_simplejwt.tokens import AccessToken
   
   token = AccessToken('your_token_here')
   print(token.payload)  # See token claims
   ```

3. **Verify Authentication**
   ```bash
   # Test if token works
   curl -X GET http://localhost:8000/api/users/profile/ \
     -H "Authorization: Bearer YOUR_TOKEN"
   ```

---

## Summary

### Quick Reference

| Endpoint | Method | Auth Required | Purpose |
|----------|--------|---------------|---------|
| `/api/users/auth/phone/` | POST | No | Request/verify OTP |
| `/api/users/login/password/` | POST | No | Login with password |
| `/api/users/token/refresh/` | POST | No | Refresh access token |
| `/api/users/profile/` | GET/PATCH | Yes | Get/update profile |

### Token Lifetimes

- **Access Token:** 45 minutes
- **Refresh Token:** 1 day

### Authentication Flow

1. Authenticate (phone OTP or password) → Get tokens
2. Use access token for API requests
3. When access token expires → Refresh using refresh token
4. When refresh token expires → Authenticate again

---

## Additional Resources

- [Django REST Framework JWT Documentation](https://django-rest-framework-simplejwt.readthedocs.io/)
- [JWT.io - JWT Debugger](https://jwt.io)
- [Django REST Framework Permissions](https://www.django-rest-framework.org/api-guide/permissions/)

---

**Last Updated:** 2025-01-02  
**API Version:** 1.0

