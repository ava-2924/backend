# Session and Cookie Management Requirements for Tour APIs

## Answer to Your Question

**YES, session and cookie management MUST be applied to ALL tour APIs that need to track user state** (like which user has chosen their room and which one has chosen their flight).

## Why Sessions Are Required

The backend uses Django sessions to track the booking flow:
1. **Hotel Search** → Initializes session with search parameters
2. **Room Selection** → Saves hotel + room choice to session
3. **Flight Selection** → Saves flight choice to session (requires room to be selected first)
4. **Passenger Info** → Saves passenger details to session (requires room + flight)

Without proper session/cookie management, the backend **cannot distinguish between different users** and will return errors like:
- "Please search for hotels first"
- "Please select a room first"
- "Please select a hotel first"

## How Sessions Work

### 1. Session Initialization (Automatic)
When a user calls `POST /api/tour/search/hotels/`, the backend:
- Automatically creates a Django session
- Stores a session ID in a cookie (`tourbin_booking_session`)
- Saves search parameters (origin, destination, departure_date, rooms) to the session

### 2. Session Tracking (Required for All Stateful APIs)
All subsequent APIs that need to track user choices must:
- **Receive the session cookie** from the frontend
- **Read from the session** to get previous selections
- **Write to the session** to save new selections

## APIs That Require Session Management

### ✅ APIs That MUST Use Sessions

1. **`POST /api/tour/search/hotels/`**
   - **Purpose:** Search hotels for tour packages
   - **Session Action:** Initializes session automatically
   - **Cookie Required:** YES (to create session)

2. **`POST /api/tour/booking/session/room/save/`**
   - **Purpose:** Save room selection (hotel + room)
   - **Session Action:** Reads search_params, saves room_selection
   - **Cookie Required:** YES (to read search_params and save room)
   - **Validation:** Checks if search_params exist (returns error if not)

3. **`POST /api/tour/flight-options/`**
   - **Purpose:** Get flight options for selected hotel/room
   - **Session Action:** Reads room_selection to get package_id, departure_id
   - **Cookie Required:** YES (to read room_selection)
   - **Validation:** Checks if room is selected (returns "Please select a room first" if not)

4. **`POST /api/tour/booking/session/flight/save/`**
   - **Purpose:** Save flight selection
   - **Session Action:** Reads room_selection, saves flight_selection
   - **Cookie Required:** YES (to read room and save flight)
   - **Validation:** Checks if room is selected (returns "Please select a room first" if not)

5. **`POST /api/tour/booking/session/passenger/save/`**
   - **Purpose:** Save passenger information
   - **Session Action:** Saves passenger_info
   - **Cookie Required:** YES

6. **`GET /api/tour/booking/session/summary/`**
   - **Purpose:** Get all booking data from session
   - **Session Action:** Reads all session data
   - **Cookie Required:** YES

7. **`POST /api/order/create/`**
   - **Purpose:** Create order from session data
   - **Session Action:** Reads all session data (room, flight, passenger)
   - **Cookie Required:** YES

### ❌ APIs That DON'T Require Sessions (Read-Only)

These APIs are stateless and don't need session management:
- `GET /api/tour/hotels/rooms/v2/` - Just fetches room options (doesn't save state)
- `GET /api/tour/packages/` - Just lists packages
- Other read-only endpoints

## Frontend Configuration (CRITICAL)

### Problem: Cookies Not Being Sent

If the frontend is not configured correctly, cookies won't be sent with requests, causing:
- Each request appears as a new user
- Session data is lost
- Errors like "Please select a room first" even after selecting

### Solution: Configure Axios

**File: `lib/axios.ts` or `utils/api.ts`**

```typescript
import axios from 'axios';

const apiClient = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api',
  withCredentials: true, // ⚠️ CRITICAL: Must be true for ALL requests
  headers: {
    'Content-Type': 'application/json',
  },
});

export default apiClient;
```

### ⚠️ Important: `withCredentials: true` Must Be Set

- **Without `withCredentials: true`:** Cookies are NOT sent → Session is lost → Backend can't track user
- **With `withCredentials: true`:** Cookies are sent automatically → Session persists → Backend can track user

## Backend Session Validation

The backend validates session state at each step:

### 1. Room Selection Save (`POST /api/tour/booking/session/room/save/`)
```python
# Checks if search_params exist
if not manager.get_search_params():
    return Response(
        {'error': 'Please search for hotels first'},
        status=status.HTTP_400_BAD_REQUEST
    )
```

### 2. Flight Options (`POST /api/tour/flight-options/`)
```python
# Checks if room is selected
if not manager.get_room_selection():
    return Response(
        {'error': 'Please select a room first'},
        status=status.HTTP_400_BAD_REQUEST
    )
```

### 3. Flight Selection Save (`POST /api/tour/booking/session/flight/save/`)
```python
# Checks if room is selected
room_selection = manager.get_room_selection()
if not room_selection:
    return Response(
        {'error': 'Please select a room first'},
        status=status.HTTP_400_BAD_REQUEST
    )
```

## Common Frontend Errors

### Error: "Please select a room first" on Flight Modal

**Cause:** Cookies not being sent, so backend can't find the room selection in session.

**Solution:**
1. Check if `withCredentials: true` is set in axios config
2. Check if CORS is configured on backend (`CORS_ALLOW_CREDENTIALS = True`)
3. Check browser DevTools → Network → Request Headers → Should see `Cookie: tourbin_booking_session=...`

### Error: "Please search for hotels first" on Room Modal

**Cause:** Session not initialized or cookies not being sent.

**Solution:**
1. Ensure hotel search API is called first (initializes session)
2. Ensure `withCredentials: true` is set
3. Check if session cookie exists in browser

## Testing Checklist

To verify session management is working:

- [ ] **Hotel Search:** Check browser DevTools → Application → Cookies → Should see `tourbin_booking_session`
- [ ] **Room Save:** Check Network tab → Request Headers → Should include `Cookie: tourbin_booking_session=...`
- [ ] **Flight Options:** Should work without errors (reads from session)
- [ ] **Flight Save:** Should work without errors (reads room from session)
- [ ] **Page Refresh:** Session data should persist after refresh

## Summary

| API Endpoint | Session Required? | Why? |
|-------------|------------------|------|
| `POST /api/tour/search/hotels/` | ✅ YES | Initializes session |
| `POST /api/tour/booking/session/room/save/` | ✅ YES | Saves room selection |
| `POST /api/tour/flight-options/` | ✅ YES | Reads room selection |
| `POST /api/tour/booking/session/flight/save/` | ✅ YES | Reads room, saves flight |
| `GET /api/tour/booking/session/summary/` | ✅ YES | Reads all session data |
| `POST /api/order/create/` | ✅ YES | Reads all session data |
| `GET /api/tour/hotels/rooms/v2/` | ❌ NO | Read-only, no state |

**Key Takeaway:** All APIs that need to track user choices (hotel, room, flight) MUST have session/cookie management enabled. The frontend MUST send cookies with every request using `withCredentials: true`.

