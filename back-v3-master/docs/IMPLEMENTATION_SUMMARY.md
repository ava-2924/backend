# Session-Based Booking Implementation Summary

## ✅ What's Been Implemented (Backend)

### 1. Session Configuration
- ✅ Django sessions configured in `settings.py`
- ✅ 20-minute session expiration
- ✅ Cookie settings (HttpOnly, Secure, SameSite)
- ✅ CORS configured for cookies

### 2. Session Manager
- ✅ `BookingSessionManager` in `tour/utils/booking_session.py`
- ✅ Removed hotel step (hotel + room on same page)
- ✅ Room selection includes hotel + room data
- ✅ Flight selection tracking
- ✅ Passenger info tracking
- ✅ 20-minute timer for passenger page

### 3. API Endpoints
- ✅ `POST /api/tour/search/hotels/` - Auto-initializes session
- ✅ `POST /api/tour/booking/session/room/save/` - Save room selection
- ✅ `POST /api/tour/booking/session/flight/save/` - Save flight selection
- ✅ `POST /api/tour/booking/session/passenger/enter/` - Start timer
- ✅ `GET /api/tour/booking/session/passenger/time/` - Check time limit
- ✅ `POST /api/tour/booking/session/passenger/save/` - Save passenger info
- ✅ `GET /api/tour/booking/session/summary/` - Get booking summary
- ✅ `POST /api/order/create/` - Reads from session

### 4. Order API
- ✅ Updated to read from session
- ✅ Validates booking completeness
- ✅ Checks 20-minute time limit
- ✅ Clears session after order creation

## 📋 What You Need to Implement (Frontend)

### 1. Axios Configuration
**File:** `lib/axios.ts`
- Configure `withCredentials: true`
- Add CSRF token handling

### 2. Hotel Search Page
**File:** `pages/tour/[origin]/[destination]/index.tsx`
- Search hotels (session auto-initialized)
- Show room modal when hotel clicked
- Save room selection to session
- Navigate to flight selection

### 3. Flight Selection Page
**File:** `pages/tour/[origin]/[destination]/[hotelId].tsx`
- Load flight options
- Save flight selection to session
- Navigate to passenger page

### 4. Passenger Info Page
**File:** `pages/tour/order/passengers.tsx`
- Start 20-minute timer
- Show countdown timer
- Save passenger info to session
- Submit order (reads from session)

## 🔄 Booking Flow

```
1. User searches hotels
   → POST /api/tour/search/hotels/
   → Session initialized automatically
   → Cookie created

2. User clicks hotel, opens room modal
   → POST /api/tour/hotels/rooms/
   → User selects room
   → POST /api/tour/booking/session/room/save/
   → Room + hotel saved to session

3. User navigates to flight selection
   → POST /api/tour/flight-options/
   → User selects flights
   → POST /api/tour/booking/session/flight/save/
   → Flights saved to session

4. User navigates to passenger page
   → POST /api/tour/booking/session/passenger/enter/
   → 20-minute timer starts
   → User enters passenger info
   → POST /api/tour/booking/session/passenger/save/
   → Passenger info saved to session

5. User submits order
   → POST /api/order/create/
   → Order API reads from session
   → Order created
   → Session cleared
```

## 🔐 How Sessions Work

### Cookies
- **Name:** `tourbin_booking_session`
- **Type:** HttpOnly (JavaScript cannot access)
- **Expires:** 20 minutes of inactivity
- **Sent:** Automatically with every request (if `withCredentials: true`)

### Session Data Structure
```javascript
{
  search_params: { origin, destination, departure_date, rooms },
  room_selection: { hotel_option_id, hotel_option_room_type_id, package_id, departure_id, ... },
  flight_selection: { flight_option_ids, package_id, departure_id },
  passenger_info: { passengers: [...] },
  passenger_page_entered: "2025-01-01T12:00:00",
  booking_step: "passenger_info"
}
```

## 📝 URL Structure

```
# Hotel search (hotel + room on same page)
/tour/iran-tehran/turkey-istanbul?from=2025-12-16&to=2025-12-20&rooms=2,3,7_2

# Flight selection
/tour/iran-tehran/turkey-istanbul/5096?from=2025-12-16&to=2025-12-20&rooms=2,3,7_2&roomId=WTYGGNWTYGGN

# Passenger info
/tour/order/passengers?origin=iran-tehran&destination=turkey-istanbul&id=d8269bc933a2938446ba8ce90b35b7db
```

**Note:** Session data is in cookies, NOT in URLs. URLs only contain search parameters.

## ⚠️ Important Notes

### ✅ DO:
- Always use `withCredentials: true` in axios
- Save selections to session after user choices
- Show 20-minute timer on passenger page
- Check time limit before submitting
- Handle session expiration gracefully

### ❌ DON'T:
- Don't store passenger info in URLs
- Don't forget `withCredentials: true`
- Don't skip saving to session
- Don't ignore time limit

## 🧪 Testing

1. **Test session initialization:**
   - Search hotels → Check browser cookies (should see session cookie)

2. **Test room selection:**
   - Select room → Check session summary API → Should see room data

3. **Test page refresh:**
   - Enter passenger info → Refresh page → Data should persist

4. **Test time limit:**
   - Enter passenger page → Wait 20 minutes → Try to submit → Should fail

5. **Test order creation:**
   - Complete all steps → Submit order → Should create order and clear session

## 📚 Documentation Files

- `FRONTEND_IMPLEMENTATION_GUIDE.md` - Complete frontend implementation guide
- `SIMPLE_SESSIONS_IMPLEMENTATION.md` - Session implementation details
- `SESSIONS_VS_REFERENCE_MODEL.md` - When to use sessions vs reference model

## 🚀 Next Steps

1. **Configure axios** with `withCredentials: true`
2. **Implement hotel search page** with room modal
3. **Implement flight selection page**
4. **Implement passenger info page** with timer
5. **Test the complete flow**

All backend code is ready! Just implement the frontend pages. 🎉

