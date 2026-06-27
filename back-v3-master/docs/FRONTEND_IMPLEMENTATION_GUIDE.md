# Frontend Implementation Guide - Session-Based Booking

## Overview

This guide explains how to implement the session-based booking flow on your Next.js frontend. The backend is already configured to use Django sessions.

## Booking Flow Steps

1. **Hotel Search Page** - User searches hotels (session initialized automatically)
2. **Room Selection Modal** - User selects hotel + room (saved to session)
3. **Flight Selection Page** - User selects flights (saved to session)
4. **Passenger Info Page** - User enters passenger details (saved to session, 20-minute timer)

## How Sessions Work

### Cookies
- Django automatically creates a session cookie (`tourbin_booking_session`)
- Cookie is sent automatically with every request (if `withCredentials: true`)
- Cookie is HttpOnly (JavaScript cannot access it - security feature)
- Cookie expires after 20 minutes of inactivity

### URL Structure

Your URLs should look like this:

```
# Hotel search page (hotel + room selection on same page)
/tour/[origin]/[destination]?from=2025-12-16&to=2025-12-20&rooms=2,3,7_2

# Flight selection page
/tour/[origin]/[destination]/[hotelId]?from=2025-12-16&to=2025-12-20&rooms=2,3,7_2&roomId=WTYGGNWTYGGN

# Passenger info page
/tour/order/passengers?origin=iran-tehran&destination=turkey-istanbul&id=d8269bc933a2938446ba8ce90b35b7db
```

**Important:** 
- Session data is stored in **cookies**, NOT in URLs
- URLs only contain search parameters and IDs (non-sensitive data)
- Passenger info is **never** in URLs (only in session cookie)

## What's Already Implemented (Backend)

✅ Session configuration in Django
✅ Session manager utility (`BookingSessionManager`)
✅ API endpoints for saving selections
✅ Order API reads from session
✅ 20-minute timer for passenger page

## What You Need to Implement (Frontend)

### 1. Axios Configuration

**File: `lib/axios.ts` or `utils/api.ts`**

```typescript
import axios from 'axios';

const apiClient = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api',
  withCredentials: true, // CRITICAL: Always send cookies
  headers: {
    'Content-Type': 'application/json',
  },
});

// Add CSRF token if needed (Django CSRF)
apiClient.interceptors.request.use((config) => {
  // Get CSRF token from cookie or meta tag
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute('content');
  if (csrfToken) {
    config.headers['X-CSRFToken'] = csrfToken;
  }
  return config;
});

export default apiClient;
```

### 2. Hotel Search Page (Hotel + Room Selection)

**File: `pages/tour/[origin]/[destination]/index.tsx`**

```typescript
import { useRouter } from 'next/router';
import { useEffect, useState } from 'react';
import apiClient from '@/lib/axios';

export default function HotelSearchPage() {
  const router = useRouter();
  const { origin, destination, from, to, rooms } = router.query;
  const [hotels, setHotels] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedHotel, setSelectedHotel] = useState(null);
  const [roomOptions, setRoomOptions] = useState([]);
  const [showRoomModal, setShowRoomModal] = useState(false);

  useEffect(() => {
    if (origin && destination && from && to && rooms) {
      fetchHotels();
    }
  }, [origin, destination, from, to, rooms]);

  const fetchHotels = async () => {
    setLoading(true);
    try {
      // This API automatically initializes session
      const response = await apiClient.post('/tour/search/hotels/', {
        origin: origin as string,
        destination: destination as string,
        departure_date: from as string,
        rooms: parseRoomsFromUrl(rooms as string),
      });
      
      setHotels(response.data.results);
    } catch (error) {
      console.error('Failed to fetch hotels:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleHotelClick = async (hotel: any) => {
    setSelectedHotel(hotel);
    
    // Fetch room options for this hotel
    try {
      const response = await apiClient.post('/tour/hotels/rooms/', {
        hotel_ids: [hotel.id],
        rooms: parseRoomsFromUrl(rooms as string),
      });
      
      setRoomOptions(response.data.room_options);
      setShowRoomModal(true);
    } catch (error) {
      console.error('Failed to fetch room options:', error);
    }
  };

  const handleRoomSelect = async (roomOption: any) => {
    try {
      // Save room selection to session (includes hotel + room data)
      await apiClient.post('/tour/booking/session/room/save/', {
        hotel_option_id: selectedHotel.id,
        hotel_option_room_type_id: roomOption.hotel_option_id, // From room options API
        package_id: roomOption.package_id,
        departure_id: roomOption.departure_id,
        hotel_name: selectedHotel.name,
        hotel_id: selectedHotel.id,
        room_type: roomOption.room_type,
        rooms: parseRoomsFromUrl(rooms as string),
        total_price: roomOption.total_price,
      });

      // Close modal and navigate to flight selection
      setShowRoomModal(false);
      
      // Navigate to flight selection page
      router.push({
        pathname: `/tour/${origin}/${destination}/${selectedHotel.id}`,
        query: {
          from,
          to,
          rooms,
          roomId: roomOption.hotel_option_id,
        },
      });
    } catch (error) {
      console.error('Failed to save room selection:', error);
    }
  };

  const parseRoomsFromUrl = (roomsStr: string) => {
    // Parse "2,3,7_2" format
    const parts = roomsStr.split(',');
    return parts.map((part) => {
      const [adults, children] = part.split('_');
      return {
        adults: parseInt(adults),
        children: children ? [{ age: parseInt(children) }] : [],
      };
    });
  };

  return (
    <div>
      {/* Hotel list */}
      {hotels.map((hotel) => (
        <div key={hotel.id} onClick={() => handleHotelClick(hotel)}>
          <h3>{hotel.name}</h3>
          <p>Price: {hotel.price_per_night} تومان</p>
        </div>
      ))}

      {/* Room selection modal */}
      {showRoomModal && (
        <div className="modal">
          <h2>Select Room</h2>
          {roomOptions.map((option) => (
            <div key={option.hotel_option_id} onClick={() => handleRoomSelect(option)}>
              <p>{option.room_type.name}</p>
              <p>Price: {option.total_price} تومان</p>
              <p>{option.message}</p>
            </div>
          ))}
          <button onClick={() => setShowRoomModal(false)}>Close</button>
        </div>
      )}
    </div>
  );
}
```

### 3. Flight Selection Page

**File: `pages/tour/[origin]/[destination]/[hotelId].tsx`**

```typescript
import { useRouter } from 'next/router';
import { useEffect, useState } from 'react';
import apiClient from '@/lib/axios';

export default function FlightSelectionPage() {
  const router = useRouter();
  const { origin, destination, hotelId, from, to, rooms, roomId } = router.query;
  const [flightOptions, setFlightOptions] = useState([]);
  const [selectedFlights, setSelectedFlights] = useState<number[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Get room selection from session to get package_id and departure_id
    loadFlightOptions();
  }, []);

  const loadFlightOptions = async () => {
    try {
      // Get booking summary to get room selection
      const summaryResponse = await apiClient.get('/tour/booking/session/summary/');
      const roomSelection = summaryResponse.data.room;

      if (!roomSelection) {
        alert('Please select a room first');
        router.back();
        return;
      }

      // Fetch flight options
      const response = await apiClient.post('/tour/flight-options/', {
        package_id: roomSelection.package_id,
        hotel_option_id: roomSelection.hotel_option_room_type_id,
        departure_id: roomSelection.departure_id,
      });

      setFlightOptions(response.data.flight_options);
    } catch (error) {
      console.error('Failed to load flight options:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleFlightSelect = (flightId: number) => {
    setSelectedFlights((prev) => {
      if (prev.includes(flightId)) {
        return prev.filter((id) => id !== flightId);
      }
      return [...prev, flightId];
    });
  };

  const handleContinue = async () => {
    if (selectedFlights.length === 0) {
      alert('Please select at least one flight');
      return;
    }

    try {
      // Get room selection for package_id and departure_id
      const summaryResponse = await apiClient.get('/tour/booking/session/summary/');
      const roomSelection = summaryResponse.data.room;

      // Save flight selection to session
      await apiClient.post('/tour/booking/session/flight/save/', {
        flight_option_ids: selectedFlights,
        package_id: roomSelection.package_id,
        departure_id: roomSelection.departure_id,
      });

      // Navigate to passenger info page
      router.push({
        pathname: '/tour/order/passengers',
        query: {
          origin,
          destination,
          id: hotelId,
        },
      });
    } catch (error) {
      console.error('Failed to save flight selection:', error);
    }
  };

  return (
    <div>
      <h1>Select Flights</h1>
      {flightOptions.map((flight) => (
        <div key={flight.id}>
          <input
            type="checkbox"
            checked={selectedFlights.includes(flight.id)}
            onChange={() => handleFlightSelect(flight.id)}
          />
          <div>
            {flight.routes.map((route, idx) => (
              <div key={idx}>
                <p>{route.origin} → {route.destination}</p>
                <p>Flight: {route.flight_number}</p>
                <p>Time: {route.departure_time}</p>
              </div>
            ))}
          </div>
        </div>
      ))}
      <button onClick={handleContinue}>Continue to Passenger Info</button>
    </div>
  );
}
```

### 4. Passenger Info Page (with 20-minute timer)

**File: `pages/tour/order/passengers.tsx`**

```typescript
import { useRouter } from 'next/router';
import { useEffect, useState } from 'react';
import apiClient from '@/lib/axios';

export default function PassengersPage() {
  const router = useRouter();
  const [passengers, setPassengers] = useState([]);
  const [remainingTime, setRemainingTime] = useState<number | null>(null);
  const [expired, setExpired] = useState(false);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    // Mark entry to passenger page (starts 20-minute timer)
    enterPassengerPage();

    // Check time limit every 10 seconds
    const interval = setInterval(checkTimeLimit, 10000);

    return () => clearInterval(interval);
  }, []);

  const enterPassengerPage = async () => {
    try {
      await apiClient.post('/tour/booking/session/passenger/enter/');
      checkTimeLimit();
    } catch (error: any) {
      if (error.response?.status === 400) {
        // Missing room or flight selection
        alert(error.response.data.error);
        router.back();
      }
    }
  };

  const checkTimeLimit = async () => {
    try {
      const response = await apiClient.get('/tour/booking/session/passenger/time/');

      if (response.data.expired) {
        setExpired(true);
        alert('Time limit exceeded. Please start over.');
        router.push('/');
      } else {
        setRemainingTime(response.data.remaining_seconds);
      }
    } catch (error) {
      console.error('Failed to check time limit:', error);
    }
  };

  const handlePassengerChange = (index: number, field: string, value: any) => {
    const updated = [...passengers];
    updated[index] = { ...updated[index], [field]: value };
    setPassengers(updated);
  };

  const handleSavePassengerInfo = async () => {
    try {
      // Save passenger info to session
      await apiClient.post('/tour/booking/session/passenger/save/', {
        passengers: passengers,
      });
    } catch (error: any) {
      if (error.response?.status === 410) {
        alert('Time limit exceeded. Please start over.');
        router.push('/');
      } else {
        console.error('Failed to save passenger info:', error);
      }
    }
  };

  const handleSubmitOrder = async () => {
    setLoading(true);
    try {
      // First save passenger info
      await handleSavePassengerInfo();

      // Create order (reads from session automatically)
      const response = await apiClient.post(
        '/order/create/',
        {}, // Empty body - order API uses session data
        {
          headers: {
            Authorization: `Bearer ${getAuthToken()}`, // JWT token for authenticated user
          },
        }
      );

      // Redirect to payment/confirmation
      router.push(`/order/${response.data.id}/payment`);
    } catch (error: any) {
      if (error.response?.status === 410) {
        alert('Time limit exceeded. Please start over.');
        router.push('/');
      } else if (error.response?.status === 400) {
        alert(error.response.data.error);
      } else {
        console.error('Failed to create order:', error);
      }
    } finally {
      setLoading(false);
    }
  };

  const formatTime = (seconds: number) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  if (expired) {
    return (
      <div>
        <h1>Time Limit Exceeded</h1>
        <p>Your booking session has expired. Please start over.</p>
        <button onClick={() => router.push('/')}>Start New Booking</button>
      </div>
    );
  }

  return (
    <div>
      {/* Timer */}
      {remainingTime !== null && (
        <div className="timer" style={{ 
          position: 'fixed', 
          top: 20, 
          right: 20, 
          background: 'red', 
          color: 'white', 
          padding: '10px',
          borderRadius: '5px'
        }}>
          Time remaining: {formatTime(remainingTime)}
        </div>
      )}

      <h1>Passenger Information</h1>

      {/* Passenger form */}
      {passengers.map((passenger, index) => (
        <div key={index}>
          <h3>Passenger {index + 1}</h3>
          <input
            type="text"
            placeholder="First Name (English)"
            value={passenger.first_name_en || ''}
            onChange={(e) => handlePassengerChange(index, 'first_name_en', e.target.value)}
          />
          <input
            type="text"
            placeholder="Last Name (English)"
            value={passenger.last_name_en || ''}
            onChange={(e) => handlePassengerChange(index, 'last_name_en', e.target.value)}
          />
          {/* Add more fields as needed */}
        </div>
      ))}

      <button onClick={handleSavePassengerInfo}>Save (Auto-saves to session)</button>
      <button onClick={handleSubmitOrder} disabled={loading}>
        {loading ? 'Creating Order...' : 'Submit Order'}
      </button>
    </div>
  );
}

// Helper function to get auth token
function getAuthToken(): string {
  // Get from localStorage, cookie, or context
  return localStorage.getItem('auth_token') || '';
}
```

## API Endpoints Summary

### Backend Endpoints (Already Implemented)

1. **POST `/api/tour/search/hotels/`** - Search hotels (auto-initializes session)
2. **POST `/api/tour/hotels/rooms/`** - Get room options for hotels
3. **POST `/api/tour/booking/session/room/save/`** - Save room selection to session
4. **POST `/api/tour/flight-options/`** - Get flight options
5. **POST `/api/tour/booking/session/flight/save/`** - Save flight selection to session
6. **POST `/api/tour/booking/session/passenger/enter/`** - Start 20-minute timer
7. **GET `/api/tour/booking/session/passenger/time/`** - Check remaining time
8. **POST `/api/tour/booking/session/passenger/save/`** - Save passenger info to session
9. **GET `/api/tour/booking/session/summary/`** - Get all booking data from session
10. **POST `/api/order/create/`** - Create order (reads from session)

## Key Points

### ✅ What You Must Do:

1. **Always use `withCredentials: true`** in axios requests
2. **Save selections to session** after user makes choices
3. **Show 20-minute timer** on passenger page
4. **Check time limit** before submitting order
5. **Handle session expiration** gracefully

### ✅ What's Automatic:

1. **Session initialization** - Happens automatically on hotel search
2. **Cookie handling** - Browser sends cookies automatically
3. **Session persistence** - Data survives page refreshes
4. **Order creation** - Reads from session automatically

### ❌ What NOT to Do:

1. **Don't store passenger info in URLs** - Only in session
2. **Don't forget `withCredentials: true`** - Cookies won't work
3. **Don't skip saving to session** - Data will be lost
4. **Don't ignore time limit** - Order will fail if expired

## Testing Checklist

- [ ] Hotel search initializes session
- [ ] Room selection saves to session
- [ ] Flight selection saves to session
- [ ] Passenger info saves to session
- [ ] Page refresh preserves data
- [ ] 20-minute timer works
- [ ] Order creation reads from session
- [ ] Session clears after order

## Troubleshooting

### Cookies not working?
- Check `withCredentials: true` in axios
- Check CORS settings on backend
- Check browser console for cookie errors

### Session data lost on refresh?
- Check if session is being saved
- Check browser cookies (should see `tourbin_booking_session`)
- Check session expiration time

### Time limit not working?
- Check if `enter_passenger_page` is called
- Check API response for remaining time
- Check if timer is updating

## Summary

**Backend:** ✅ Fully implemented
**Frontend:** You need to implement the 3 pages above

The flow is:
1. Search hotels → Session auto-initialized
2. Select room → Save to session
3. Select flights → Save to session
4. Enter passenger info → Save to session + 20-min timer
5. Submit order → Reads from session

All data persists in cookies automatically! 🎉

