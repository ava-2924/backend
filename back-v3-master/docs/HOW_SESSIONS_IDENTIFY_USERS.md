# How Django Sessions Identify and Distinguish Users

## Quick Answer

Django sessions use **cookie-based session IDs** to identify each user. Each browser/client gets a **unique session ID** stored in a cookie. When a request comes in, Django extracts the session ID from the cookie and retrieves the corresponding session data from the database.

**Important:** Sessions are **per-browser/client**, not per-user (unless the user is authenticated). Each new browser/incognito window gets its own session.

## Detailed Explanation

### 1. How Session IDs Work

#### Step-by-Step Process

1. **First Request (No Session Exists)**
   ```
   Browser → API Request (no cookie)
   ↓
   Django Middleware: No session cookie found
   ↓
   Django creates NEW session ID (e.g., "abc123xyz")
   ↓
   Django stores session ID in cookie
   ↓
   Response sent with Set-Cookie header
   ```

2. **Subsequent Requests**
   ```
   Browser → API Request (includes cookie: sessionid=abc123xyz)
   ↓
   Django Middleware: Extracts session ID from cookie
   ↓
   Django looks up session data using session ID
   ↓
   Retrieves booking data from database
   ↓
   request.session now contains user's booking data
   ```

### 2. Session Cookie Mechanism

#### Cookie Details

```python
# Cookie name (configured in settings.py)
SESSION_COOKIE_NAME = 'tourbin_booking_session'

# Cookie properties
SESSION_COOKIE_HTTPONLY = True    # JavaScript cannot access (security)
SESSION_COOKIE_SECURE = True       # HTTPS only in production
SESSION_COOKIE_SAMESITE = 'Lax'   # CSRF protection
SESSION_COOKIE_AGE = 1200          # 20 minutes expiration
```

#### Example Cookie

```
Set-Cookie: tourbin_booking_session=abc123xyz789; 
            HttpOnly; 
            Secure; 
            SameSite=Lax; 
            Path=/; 
            Max-Age=1200
```

### 3. Django Middleware Process

#### How SessionMiddleware Works

```python
# Django SessionMiddleware (simplified)
class SessionMiddleware:
    def process_request(self, request):
        # 1. Extract session ID from cookie
        session_key = request.COOKIES.get('tourbin_booking_session')
        
        # 2. Create session store object
        request.session = SessionStore(session_key)
        
        # If no session_key, Django will create one automatically
        # when session data is first saved

    def process_response(self, request, response):
        # 3. Save session if modified
        if request.session.modified:
            request.session.save()
            
        # 4. Set cookie with session ID
        if request.session.session_key:
            response.set_cookie(
                'tourbin_booking_session',
                request.session.session_key,
                max_age=1200,
                httponly=True,
                secure=True,
                samesite='Lax'
            )
```

### 4. Session Storage in Database

#### Database Table Structure

```sql
-- django_session table
CREATE TABLE django_session (
    session_key VARCHAR(40) PRIMARY KEY,  -- The session ID (e.g., "abc123xyz")
    session_data TEXT,                     -- Encrypted session data (JSON)
    expire_date DATETIME                   -- When session expires
);
```

#### Example Session Data

```python
# Session ID: "abc123xyz789"
# Session Data (stored encrypted):
{
    "search_params": {
        "origin": "تهران",
        "destination": "استانبول",
        "rooms": [...]
    },
    "room_selection": {
        "hotel_option_id": 7,
        "package_id": 4,
        ...
    },
    "booking_step": "room_selected"
}
```

### 5. How Users Are Distinguished

#### Scenario 1: Different Browsers (Same User)

```
User opens Chrome → Gets session ID: "session_chrome_123"
User opens Firefox → Gets session ID: "session_firefox_456"

Each browser has its OWN session and booking data!
```

#### Scenario 2: Same Browser, Different Users

```
User A on Browser → Gets session ID: "session_user_a_123"
User B on same Browser (after clearing cookies) → Gets session ID: "session_user_b_456"

Each user has its OWN session!
```

#### Scenario 3: Incognito/Private Mode

```
Normal window → Gets session ID: "session_normal_123"
Incognito window → Gets session ID: "session_incognito_456"

Each window has its OWN session (cookies don't share)!
```

### 6. Session ID Generation

#### How Django Creates Session IDs

```python
# Django generates session IDs using:
import secrets

session_key = secrets.token_urlsafe(32)
# Example: "abc123xyz789-def456uvw012-ghi789rst345"
```

**Characteristics:**
- ✅ **Cryptographically secure** - Unpredictable
- ✅ **Unique** - Extremely low collision probability
- ✅ **40 characters** - Long enough to be secure
- ✅ **URL-safe** - Can be used in URLs if needed

### 7. Code Example: How BookingSessionManager Uses Sessions

```python
# When hotel search API is called
def post(self, request):
    # Django middleware has already:
    # 1. Extracted session ID from cookie
    # 2. Loaded session data into request.session
    
    manager = BookingSessionManager(request)
    # request.session is already available!
    # It contains the session data for THIS specific browser/client
    
    # Check if session has booking data
    search_params = manager.get_search_params()
    
    if not search_params:
        # New session - initialize booking
        manager.initialize_booking({
            'origin': 'تهران',
            'destination': 'استانبول',
            ...
        })
        # Session ID is automatically created and saved to cookie
    
    # Each request from same browser gets same session
    # Each request from different browser gets different session
```

### 8. Visual Flow Diagram

```
┌─────────────────────────────────────────────────────────┐
│  Request 1: User A in Chrome                           │
├─────────────────────────────────────────────────────────┤
│  1. Browser sends request (no cookie yet)              │
│  2. Django creates session ID: "chrome_session_abc"    │
│  3. Django stores booking data with this ID            │
│  4. Response includes cookie: tourbin_booking_session  │
│     = chrome_session_abc                               │
└─────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────┐
│  Request 2: User A in Chrome (same browser)            │
├─────────────────────────────────────────────────────────┤
│  1. Browser sends request WITH cookie:                 │
│     tourbin_booking_session=chrome_session_abc         │
│  2. Django extracts session ID from cookie             │
│  3. Django looks up session data using "chrome_abc"    │
│  4. request.session contains User A's booking data     │
└─────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────┐
│  Request 3: User B in Firefox (different browser)      │
├─────────────────────────────────────────────────────────┤
│  1. Browser sends request (no cookie)                  │
│  2. Django creates NEW session ID: "firefox_session_xyz"│
│  3. Django stores User B's booking data with this ID   │
│  4. Response includes cookie: tourbin_booking_session  │
│     = firefox_session_xyz                              │
│                                                         │
│  User B's session is COMPLETELY SEPARATE from User A!  │
└─────────────────────────────────────────────────────────┘
```

### 9. Important Points

#### ✅ Sessions are Per-Browser/Client

- Each browser gets its own session
- Each incognito window gets its own session
- Each device gets its own session
- Sessions are **NOT** tied to authenticated users (unless you explicitly link them)

#### ✅ Session ID is the Key

- Session ID is stored in cookie
- Cookie is sent automatically by browser
- Django uses session ID to look up data
- No need to manually pass session ID in requests

#### ✅ Multiple Users Can Use Same Device

- If User A uses Chrome → Session A
- If User B uses Chrome (after clearing cookies) → Session B
- If User A and B use different browsers → Different sessions
- If User A logs in and logs out, session persists (unless cleared)

### 10. Relationship with Authentication

#### Unauthenticated Users (Current Booking Flow)

```python
# Booking sessions work WITHOUT authentication
# Each browser gets its own session regardless of who uses it

def post(self, request):
    # request.user might be AnonymousUser
    # But request.session still works!
    
    manager = BookingSessionManager(request)
    # Session data is tied to browser, not user account
```

#### Authenticated Users (Order Creation)

```python
# When creating order, user must be authenticated
# But session is still separate from user account

def post(self, request):
    # User must be logged in (JWT token required)
    if not request.user.is_authenticated:
        return Response({'error': 'Authentication required'})
    
    # Get booking data from session (browser-based)
    manager = BookingSessionManager(request)
    booking_data = manager.get_room_selection()
    
    # Create order for authenticated user
    order = Order.objects.create(
        user=request.user,  # User account
        ...  # Data from session
    )
```

**Key Insight:** 
- **Session** = Browser/client identifier (temporary)
- **User Account** = Persistent user identity (login)
- They are **separate** but can be **linked** during order creation

### 11. Testing Different Scenarios

#### Test 1: Same Browser, Multiple Tabs

```javascript
// Tab 1: Start booking
POST /api/tour/search/hotels/ 
// Gets session ID: "abc123"

// Tab 2: Same browser, different tab
POST /api/tour/search/hotels/
// Gets SAME session ID: "abc123"
// Both tabs share the same session!
```

#### Test 2: Different Browsers

```javascript
// Chrome: Start booking
POST /api/tour/search/hotels/
// Gets session ID: "chrome_abc123"

// Firefox: Start booking
POST /api/tour/search/hotels/
// Gets DIFFERENT session ID: "firefox_xyz789"
// Different browsers = different sessions
```

#### Test 3: Incognito Mode

```javascript
// Normal Chrome: Start booking
POST /api/tour/search/hotels/
// Gets session ID: "normal_abc123"

// Incognito Chrome: Start booking
POST /api/tour/search/hotels/
// Gets DIFFERENT session ID: "incognito_xyz789"
// Incognito = separate session (cookies don't share)
```

### 12. Security Considerations

#### ✅ HttpOnly Cookies

```python
SESSION_COOKIE_HTTPONLY = True
```

**Protection:** JavaScript cannot access session cookie, preventing XSS attacks.

#### ✅ Secure Cookies

```python
SESSION_COOKIE_SECURE = True  # In production
```

**Protection:** Cookie only sent over HTTPS, preventing interception.

#### ✅ SameSite Protection

```python
SESSION_COOKIE_SAMESITE = 'Lax'
```

**Protection:** Prevents CSRF attacks by restricting cookie usage.

#### ✅ Session Expiration

```python
SESSION_COOKIE_AGE = 1200  # 20 minutes
```

**Protection:** Sessions expire automatically, limiting exposure window.

### 13. Common Questions

#### Q: What if two users use the same computer?

**A:** Each browser gets its own session. If User A uses Chrome and User B uses Firefox on the same computer, they have separate sessions.

#### Q: What if user clears cookies?

**A:** Session is lost. User starts with a new session (new session ID).

#### Q: What if user switches browsers?

**A:** New browser = new session. Previous booking data is not accessible.

#### Q: Can sessions be shared between devices?

**A:** No, sessions are browser-specific. If you need cross-device access, you'd need a different approach (like account-based storage or booking reference IDs).

#### Q: What happens if session expires?

**A:** Django creates a new session automatically. Previous booking data is lost.

### 14. Summary

**How Backend Knows Which User:**

1. **Browser sends cookie** with each request
2. **Cookie contains session ID** (e.g., "abc123xyz")
3. **Django extracts session ID** from cookie
4. **Django looks up session data** using session ID
5. **Session data retrieved** contains that browser's booking data

**How Users Are Distinguished:**

- ✅ **Different browsers** = Different session IDs = Different sessions
- ✅ **Same browser, different users** = Different session IDs (after cookie clear) = Different sessions
- ✅ **Same browser, same user** = Same session ID = Same session (shared booking data)

**Key Takeaway:**

Sessions are **browser/client-based**, not user-based. Each browser/client gets a unique session ID stored in a cookie, and Django uses that ID to retrieve the correct session data from the database.

