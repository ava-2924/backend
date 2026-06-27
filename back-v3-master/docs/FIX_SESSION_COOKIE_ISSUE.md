# Fix: Session Cookie Issue Causing Frontend Errors

## Problem

Frontend is getting errors like "you should choose your hotel first" even though the logic is implemented correctly.

## Root Cause

**`SESSION_COOKIE_SAMESITE = 'Lax'`** in `settings.py` is blocking cookies from being sent in cross-origin POST requests.

When frontend (e.g., `localhost:3000`) and backend (e.g., `localhost:8000`) are on different origins, browsers block `SameSite=Lax` cookies on POST requests, causing:
- Session cookie not sent → Backend can't find session → Returns errors

## Solution

### Step 1: Update `tourbin/settings.py`

Find the session configuration section (around line 81-89) and update it:

```python
# Session Configuration for Booking Flow
SESSION_ENGINE = 'django.contrib.sessions.backends.db'
SESSION_COOKIE_NAME = 'tourbin_booking_session'
SESSION_COOKIE_AGE = 1200  # 20 minutes
SESSION_COOKIE_HTTPONLY = True
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = False

# Fix: Allow cross-origin cookies for development
if DEBUG:
    # Development: Allow cross-origin cookies (different ports)
    SESSION_COOKIE_SAMESITE = 'None'
    SESSION_COOKIE_SECURE = False  # Allow HTTP in development
else:
    # Production: Adjust based on your deployment
    # If frontend and backend are on different domains, use 'None'
    # If same domain, you can use 'Lax'
    SESSION_COOKIE_SAMESITE = 'None'  # Change to 'Lax' if same domain
    SESSION_COOKIE_SECURE = True  # HTTPS required in production
```

### Step 2: Restart Django Server

```bash
# Stop the server (Ctrl+C)
# Start again
python manage.py runserver
```

### Step 3: Clear Browser Cookies

1. Open browser DevTools (F12)
2. Go to Application → Cookies
3. Delete `tourbin_booking_session` cookie
4. Refresh the page

### Step 4: Verify Frontend Configuration

Ensure your frontend axios is configured with `withCredentials: true`:

```typescript
// lib/axios.ts
const apiClient = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL,
  withCredentials: true, // ⚠️ CRITICAL
});
```

## Testing

After applying the fix:

1. **Search hotels** → Check DevTools → Application → Cookies → Should see `tourbin_booking_session`
2. **Select room** → Should save without error
3. **Select flight** → Should work without "Please select a room first" error

## Verification

In browser DevTools → Network tab:
- **Request Headers** → Should include: `Cookie: tourbin_booking_session=...`
- **Response Headers** → Should include: `Set-Cookie: tourbin_booking_session=...; SameSite=None`

## Production Considerations

### If Frontend and Backend Are on Different Domains:
```python
SESSION_COOKIE_SAMESITE = 'None'
SESSION_COOKIE_SECURE = True  # HTTPS required
```

### If Frontend and Backend Are on Same Domain:
```python
SESSION_COOKIE_SAMESITE = 'Lax'  # More secure
SESSION_COOKIE_SECURE = True
```

## Why This Happens

- `SameSite=Lax`: Cookies are sent only for same-site requests (same domain)
- Cross-origin POST requests (different ports/domains) don't send `Lax` cookies
- Backend can't find session → Returns validation errors

## Additional Notes

- This is a **backend configuration issue**, not a frontend implementation issue
- The session management code is correct
- The API validation logic is correct
- The only problem is the cookie SameSite setting blocking cross-origin requests

