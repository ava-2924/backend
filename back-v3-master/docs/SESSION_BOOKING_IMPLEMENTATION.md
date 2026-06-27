# Session-Based Booking Implementation Guide

## Overview

This document provides a comprehensive guide to the session-based booking system used in TourBin. The system uses Django sessions (cookies) to manage booking state server-side, providing a secure and reliable booking flow.

## Architecture

### Core Components

1. **BookingSessionManager** (`tour/utils/booking_session.py`)
   - Manages all booking session data
   - Handles session lifecycle (initialize, update, clear)
   - Validates booking completeness
   - Tracks booking steps

2. **Session Storage**
   - Backend: Database-backed sessions (`django.contrib.sessions.backends.db`)
   - Cookie-based: Session ID stored in HttpOnly cookie
   - Automatic expiration: 20 minutes of inactivity

3. **API Endpoints**
   - `POST /api/tour/search/hotels/` - Initializes session automatically
   - `POST /api/tour/booking/session/room/save/` - Saves room selection
   - `POST /api/tour/booking/session/flight/save/` - Saves flight selection
   - `POST /api/tour/booking/session/passenger/save/` - Saves passenger info
   - `GET /api/tour/booking/session/summary/` - Retrieves all booking data
   - `POST /api/order/create/` - Creates order from session data

## Booking Flow

### Steps

1. **Search Hotels** → Session initialized automatically
   - Search parameters stored in `search_params`
   - Booking step: `search`

2. **Select Room** → Room selection saved
   - Room data stored in `room_selection`
   - Includes: `hotel_option_id`, `package_id`, `departure_id`, `room_types[]`, `total_price`, `message`
   - Booking step: `room_selected`

3. **Select Flights** → Flight selection saved
   - Flight data stored in `flight_selection`
   - Includes: `flight_option_ids[]`, `package_id`, `departure_id`
   - Booking step: `flight_selected`

4. **Enter Passenger Info** → Passenger data saved
   - Passenger data stored in `passenger_info`
   - Includes: `passengers[]`
   - Booking step: `passenger_info`

5. **Create Order** → Order created from session
   - Frontend retrieves summary from `/api/tour/booking/session/summary/`
   - Extracts required fields and sends to `/api/order/create/`
   - Session cleared after successful order creation

## Session Data Structure

### Session Keys

- `booking_data` - Metadata (created_at, updated_at)
- `search_params` - Search criteria (origin, destination, departure_date, rooms)
- `room_selection` - Room selection (hotel_option_id, package_id, departure_id, room_types, total_price, message)
- `flight_selection` - Flight selection (flight_option_ids, package_id, departure_id)
- `passenger_info` - Passenger data (passengers array)
- `booking_step` - Current step in booking flow
- `passenger_page_entered` - Timestamp for timer tracking

### Booking Steps

- `search` - Initial search state
- `room_selected` - Room selected
- `flight_selected` - Flight selected
- `passenger_info` - Passenger info entered
- `complete` - All steps complete

## Configuration

### Django Settings

```python
# Session Configuration
SESSION_ENGINE = 'django.contrib.sessions.backends.db'
SESSION_COOKIE_NAME = 'tourbin_booking_session'
SESSION_COOKIE_AGE = 1200  # 20 minutes
SESSION_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = False

# CORS Configuration
CORS_ALLOW_CREDENTIALS = True
```

## API Endpoints

### 1. Hotel Search (Session Initialization)

**POST** `/api/tour/search/hotels/`

Automatically initializes session if it doesn't exist.

**Request:**
```json
{
  "origin": "تهران",
  "destination": "استانبول",
  "departure_date": "1404-09-22",
  "rooms": [
    {"adults": 2, "children": [{"age": 5}]}
  ]
}
```

**Response:** Hotel search results

### 2. Save Room Selection

**POST** `/api/tour/booking/session/room/save/`

**Request:**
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
  "message": "3 بزرگسال (قیمت پایه هر بزرگسال در هر شب: 120 تومان × 3 بزرگسال = 360 تومان)...",
  "hotel_name": "Hotel Name"
}
```

**Response:**
```json
{
  "message": "Room selection saved",
  "step": "room_selected"
}
```

### 3. Save Flight Selection

**POST** `/api/tour/booking/session/flight/save/`

**Request:**
```json
{
  "flight_option_ids": [5]
}
```

**Note:** `package_id` and `departure_id` are automatically retrieved from room selection.

**Response:**
```json
{
  "message": "Flight selection saved",
  "step": "flight_selected"
}
```

### 4. Save Passenger Info

**POST** `/api/tour/booking/session/passenger/save/`

**Request:**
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

**Response:**
```json
{
  "message": "Passenger information saved",
  "step": "passenger_info"
}
```

### 5. Get Booking Summary

**GET** `/api/tour/booking/session/summary/`

Retrieves all booking data from session.

**Response:**
```json
{
  "step": "passenger_info",
  "search_params": {
    "origin": "تهران",
    "destination": "استانبول",
    "departure_date": "1404-09-22",
    "rooms": [
      {"adults": 2, "children": [{"age": 5}]}
    ]
  },
  "room": {
    "hotel_option_id": 7,
    "package_id": 4,
    "departure_id": 8,
    "room_types": [...],
    "total_price": 360,
    "message": "..."
  },
  "flight": {
    "flight_option_ids": [5],
    "package_id": 4,
    "departure_id": 8
  },
  "passenger": {
    "passengers": [...]
  },
  "is_complete": true,
  "missing_steps": [],
  "passenger_page_expired": false,
  "remaining_time": null
}
```

### 6. Create Order

**POST** `/api/order/create/`

**Required Workflow:** 
1. Get summary from `/api/tour/booking/session/summary/`
2. Extract required fields
3. Send to this endpoint

**Request:**
```json
{
  "package_id": 4,
  "departure_id": 8,
  "hotel_option_id": 11,
  "flight_option_ids": [5],
  "rooms": [
    {"adults": 2, "children": [{"age": 5}]}
  ],
  "passengers": [...],
  "phone_number": "09123456789",
  "emergency_contact": {...},
  "notes": "Special requests",
  "customer_type": "INDIVIDUAL"
}
```

**Response:**
```json
{
  "id": 123,
  "order_number": "ORD-12345",
  "status": "PENDING",
  ...
}
```

## Security

### Session Security

- **HttpOnly Cookies:** Prevents JavaScript access (XSS protection)
- **Secure Cookies:** HTTPS only in production
- **SameSite=Lax:** CSRF protection
- **Session Expiration:** Automatic cleanup after 20 minutes
- **Server-Side Validation:** All data validated on backend

### Data Protection

- **Sensitive Data:** Passenger info stored only in session (never in URLs)
- **Session Consistency:** Order creation verifies data matches session
- **Authentication Required:** Order creation requires JWT authentication

## Tracking & Analytics

### Django Admin

Access booking sessions at `/admin/sessions/session/`

**Features:**
- View all booking sessions
- Filter by step, completion status
- See detailed booking data
- Privacy protection (masked sensitive data)

### Management Command

```bash
python manage.py analyze_booking_sessions
python manage.py analyze_booking_sessions --days 7
python manage.py analyze_booking_sessions --active-only
```

**Output:**
- Total sessions count
- Booking steps distribution
- Completion rates
- Conversion funnel
- Timer expiration rate

## Best Practices

### ✅ DO:

1. **Always use summary endpoint** before creating order
2. **Validate data** on both frontend and backend
3. **Handle errors gracefully** with clear messages
4. **Clear session** after successful order
5. **Use HTTPS** in production
6. **Set proper CORS** for cookie support

### ❌ DON'T:

1. **Don't store sensitive data** in URLs
2. **Don't rely only on frontend validation**
3. **Don't skip summary retrieval** before order creation
4. **Don't forget to clear session** after order
5. **Don't expose session IDs** in URLs

## Troubleshooting

### Sessions not persisting?

- Check `SESSION_SAVE_EVERY_REQUEST = True`
- Verify CORS credentials: `CORS_ALLOW_CREDENTIALS = True`
- Ensure `withCredentials: true` in frontend requests
- Check cookie settings (HttpOnly, Secure, SameSite)

### Can't retrieve session data?

- Verify session middleware is in `MIDDLEWARE`
- Check session backend in settings
- Ensure cookies are being sent (check browser DevTools)
- Verify session hasn't expired

### Order creation fails?

- Ensure all steps are complete (check summary)
- Verify required fields are extracted correctly
- Check authentication token
- Verify session data matches request data

## Migration Notes

### From Stateless to Session-Based

1. **Backend:** Already implemented - no migration needed
2. **Frontend:** Must update to use session endpoints
3. **Testing:** Test session persistence across page refreshes
4. **Deployment:** Ensure session backend is configured correctly

## Performance Considerations

- **Database Sessions:** May add query overhead (consider Redis for production)
- **Session Size:** Keep session data minimal (store IDs, not full objects)
- **Expiration:** Regular cleanup of expired sessions
- **Caching:** Consider cached_db backend for better performance

## Summary

✅ **Sessions handle everything** - storage, persistence, security
✅ **Simple implementation** - use BookingSessionManager
✅ **Secure by default** - HttpOnly cookies, server-side validation
✅ **User-friendly** - data survives page refreshes
✅ **Best practice workflow** - summary endpoint → extract → create order

For Next.js frontend implementation, see `NEXTJS_FRONTEND_IMPLEMENTATION.md`.

