# Backend Misconfiguration Analysis

## Potential Issues Found

After analyzing the backend implementation, I found **one critical misconfiguration** that could cause the frontend errors:

### 🔴 Issue #1: `SESSION_COOKIE_SAMESITE = 'Lax'` May Block Cross-Origin Cookies

**Location:** `tourbin/settings.py` line 87

**Current Setting:**
```python
SESSION_COOKIE_SAMESITE = 'Lax'  # CSRF protection
```

**Problem:**
- `SameSite=Lax` cookies are **NOT sent** with cross-site POST requests
- If frontend (e.g., `http://localhost:3000`) and backend (e.g., `http://localhost:8000`) are on different origins, the browser will **block the cookie** on POST requests
- This causes the backend to see each request as a new user with no session data

**When This Happens:**
- Frontend on `http://localhost:3000` (Next.js)
- Backend on `http://localhost:8000` (Django)
- Browser blocks cookie → Session lost → "Please select a room first" error

**Solution:**

For **development** (different origins), change to:
```python
SESSION_COOKIE_SAMESITE = 'None'  # Allow cross-origin cookies
SESSION_COOKIE_SECURE = True  # Required when SameSite=None (even in dev with HTTPS)
```

**OR** for **development only** (if using HTTP):
```python
# Development: Allow cross-origin cookies
if DEBUG:
    SESSION_COOKIE_SAMESITE = 'None'
    SESSION_COOKIE_SECURE = False  # Only for HTTP in development
else:
    SESSION_COOKIE_SAMESITE = 'Lax'  # Production: More secure
    SESSION_COOKIE_SECURE = True
```

**For Production:**
- If frontend and backend are on the same domain (e.g., `app.example.com` and `api.example.com`), you can keep `Lax`
- If they're on different domains, you **must** use `None` with `Secure=True` (HTTPS required)

---

### ✅ What's Correctly Configured

1. **CORS Settings** ✅
   - `CORS_ALLOW_CREDENTIALS = True` - Correct
   - `CORS_ALLOW_HEADERS` includes `'cookie'` - Correct

2. **Session Settings** ✅
   - `SESSION_ENGINE = 'django.contrib.sessions.backends.db'` - Correct
   - `SESSION_SAVE_EVERY_REQUEST = True` - Correct (extends session on each request)
   - `SESSION_COOKIE_HTTPONLY = True` - Correct (security)
   - `SESSION_COOKIE_AGE = 1200` - Correct (20 minutes)

3. **Session Initialization** ✅
   - `TourHotelSearchView` correctly initializes session
   - `BookingSessionManager` correctly creates and manages sessions

4. **API Validation** ✅
   - Room selection save checks for search_params - Correct
   - Flight options checks for room selection - Correct
   - Flight save checks for room selection - Correct

---

## Recommended Fix

### Update `tourbin/settings.py`:

```python
# Session Configuration for Booking Flow
SESSION_ENGINE = 'django.contrib.sessions.backends.db'
SESSION_COOKIE_NAME = 'tourbin_booking_session'
SESSION_COOKIE_AGE = 1200  # 20 minutes
SESSION_COOKIE_HTTPONLY = True
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = False

# SameSite cookie setting - CRITICAL for cross-origin requests
if DEBUG:
    # Development: Allow cross-origin cookies (frontend and backend on different ports)
    SESSION_COOKIE_SAMESITE = 'None'
    SESSION_COOKIE_SECURE = False  # Allow HTTP in development
else:
    # Production: Use Lax if same domain, None if different domains
    # If frontend and backend are on different domains, change to 'None' and ensure HTTPS
    SESSION_COOKIE_SAMESITE = 'Lax'  # Change to 'None' if different domains
    SESSION_COOKIE_SECURE = True  # HTTPS required in production
```

---

## Testing the Fix

After applying the fix:

1. **Clear browser cookies** (important!)
2. **Restart Django server**
3. **Test the flow:**
   - Search hotels → Should create session cookie
   - Select room → Should save to session (no error)
   - Select flight → Should read from session (no error)

4. **Verify in browser DevTools:**
   - Application → Cookies → Should see `tourbin_booking_session`
   - Network → Request Headers → Should include `Cookie: tourbin_booking_session=...`
   - Network → Response Headers → Should see `Set-Cookie: tourbin_booking_session=...; SameSite=None`

---

## Additional Considerations

### If Frontend and Backend Are on Same Domain

If you deploy with:
- Frontend: `https://app.tourbin.com`
- Backend: `https://api.tourbin.com`

These are **different domains**, so you still need `SameSite=None` with `Secure=True`.

### If Using Subdomains

If you deploy with:
- Frontend: `https://app.tourbin.com`
- Backend: `https://app.tourbin.com/api` (same domain)

Then `SameSite=Lax` will work fine.

---

## Summary

**The main issue is likely `SESSION_COOKIE_SAMESITE = 'Lax'` blocking cross-origin cookies.**

**Quick Fix:**
1. Change `SESSION_COOKIE_SAMESITE = 'None'` for development
2. Ensure frontend uses `withCredentials: true` in axios
3. Test the booking flow

**If the issue persists after this fix, check:**
- Frontend axios configuration (`withCredentials: true`)
- Browser console for cookie errors
- Network tab to verify cookies are being sent/received







