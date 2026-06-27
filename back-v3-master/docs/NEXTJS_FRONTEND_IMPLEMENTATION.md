# Next.js Frontend Implementation Guide - Session-Based Booking

## Overview

This guide provides step-by-step instructions for implementing the session-based booking flow in your Next.js frontend application.

## Prerequisites

- Next.js application
- Axios or fetch for API calls
- Authentication setup (JWT tokens)
- Cookie handling enabled

## Setup

### 1. Configure Axios Client

Create `lib/axios.ts`:

```typescript
import axios from 'axios';

const apiClient = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api',
  withCredentials: true, // CRITICAL: Always send cookies for sessions
  headers: {
    'Content-Type': 'application/json',
  },
});

// Add auth token to requests (if authenticated)
apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('auth_token'); // or your auth storage
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Handle errors
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      // Handle unauthorized
      localStorage.removeItem('auth_token');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);

export default apiClient;
```

## Booking Flow Implementation

### Step 1: Hotel Search Page

**File:** `pages/tour/[origin]/[destination]/index.tsx`

```typescript
import { useEffect, useState } from 'react';
import { useRouter } from 'next/router';
import apiClient from '@/lib/axios';

interface Room {
  adults: number;
  children: Array<{ age: number }>;
}

export default function HotelSearchPage() {
  const router = useRouter();
  const { origin, destination, from, to, rooms } = router.query;
  const [hotels, setHotels] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedHotel, setSelectedHotel] = useState(null);
  const [roomOptions, setRoomOptions] = useState([]);
  const [showRoomModal, setShowRoomModal] = useState(false);

  // Parse rooms from URL query (format: "2,3_1" = 2 adults, 3 adults + 1 child)
  const parseRoomsFromUrl = (roomsStr: string): Room[] => {
    if (!roomsStr) return [];
    const parts = roomsStr.toString().split(',');
    return parts.map((part) => {
      const [adults, children] = part.split('_');
      return {
        adults: parseInt(adults),
        children: children ? [{ age: parseInt(children) }] : [],
      };
    });
  };

  // Fetch hotels (session initialized automatically)
  useEffect(() => {
    if (origin && destination && from && to && rooms) {
      fetchHotels();
    }
  }, [origin, destination, from, to, rooms]);

  const fetchHotels = async () => {
    setLoading(true);
    try {
      const roomsData = parseRoomsFromUrl(rooms as string);
      
      const response = await apiClient.post('/tour/search/hotels/', {
        origin: origin as string,
        destination: destination as string,
        departure_date: from as string,
        rooms: roomsData,
      });

      setHotels(response.data.results);
      // Session is automatically initialized by backend
    } catch (error) {
      console.error('Failed to fetch hotels:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleHotelClick = async (hotel: any) => {
    setSelectedHotel(hotel);
    
    try {
      // Fetch room options for this hotel
      const roomsData = parseRoomsFromUrl(rooms as string);
      
      const response = await apiClient.post('/tour/hotels/rooms/v2/', {
        hotel_option_ids: [hotel.id],
        rooms: roomsData,
        departure_date: from as string,
      });

      setRoomOptions(response.data.room_options);
      setShowRoomModal(true);
    } catch (error) {
      console.error('Failed to fetch room options:', error);
    }
  };

  const handleRoomSelect = async (roomOption: any) => {
    try {
      // Save room selection to session
      await apiClient.post('/tour/booking/session/room/save/', {
        hotel_option_id: roomOption.hotel_option_id,
        package_id: roomOption.package_id,
        departure_id: roomOption.departure_id,
        room_types: roomOption.room_types,
        total_price: roomOption.total_price,
        message: roomOption.message,
        hotel_name: selectedHotel?.name,
      });

      setShowRoomModal(false);

      // Navigate to flight selection
      router.push({
        pathname: `/tour/${origin}/${destination}/${selectedHotel.id}`,
        query: {
          from,
          to,
          rooms,
        },
      });
    } catch (error) {
      console.error('Failed to save room selection:', error);
    }
  };

  return (
    <div>
      <h1>Hotels in {destination}</h1>
      {loading ? (
        <p>Loading...</p>
      ) : (
        <div>
          {hotels.map((hotel) => (
            <div key={hotel.id} onClick={() => handleHotelClick(hotel)}>
              <h2>{hotel.name}</h2>
              <p>Price: {hotel.price_per_night} تومان</p>
            </div>
          ))}
        </div>
      )}

      {/* Room Selection Modal */}
      {showRoomModal && (
        <RoomSelectionModal
          roomOptions={roomOptions}
          onSelect={handleRoomSelect}
          onClose={() => setShowRoomModal(false)}
        />
      )}
    </div>
  );
}
```

### Step 2: Flight Selection Page

**File:** `pages/tour/[origin]/[destination]/[hotelId].tsx`

```typescript
import { useEffect, useState } from 'react';
import { useRouter } from 'next/router';
import apiClient from '@/lib/axios';

export default function FlightSelectionPage() {
  const router = useRouter();
  const { origin, destination, hotelId, from, to, rooms } = router.query;
  const [flightOptions, setFlightOptions] = useState(null);
  const [selectedFlights, setSelectedFlights] = useState<number[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchFlightOptions();
  }, [hotelId]);

  const fetchFlightOptions = async () => {
    setLoading(true);
    try {
      // Get booking summary to extract package_id and departure_id
      const summaryResponse = await apiClient.get('/tour/booking/session/summary/');
      const summary = summaryResponse.data;

      if (!summary.room) {
        router.push(`/tour/${origin}/${destination}`);
        return;
      }

      // Fetch flight options
      const response = await apiClient.post('/tour/flight-options/', {
        package_id: summary.room.package_id,
        hotel_option_id: summary.room.room_types[0]?.hotel_option_room_type_id,
        departure_id: summary.room.departure_id,
      });

      setFlightOptions(response.data);
    } catch (error) {
      console.error('Failed to fetch flight options:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleFlightSelect = (flightId: number) => {
    setSelectedFlights([flightId]); // Assuming single flight selection
  };

  const handleContinue = async () => {
    if (selectedFlights.length === 0) {
      alert('Please select a flight');
      return;
    }

    try {
      // Save flight selection to session
      await apiClient.post('/tour/booking/session/flight/save/', {
        flight_option_ids: selectedFlights,
      });

      // Navigate to passenger info page
      router.push('/tour/order/passengers');
    } catch (error) {
      console.error('Failed to save flight selection:', error);
    }
  };

  if (loading) return <div>Loading flights...</div>;

  return (
    <div>
      <h1>Select Flight</h1>
      {flightOptions?.flight_options.map((flight: any) => (
        <div
          key={flight.id}
          onClick={() => handleFlightSelect(flight.id)}
          style={{
            border: selectedFlights.includes(flight.id) ? '2px solid blue' : '1px solid gray',
            padding: '10px',
            margin: '10px 0',
            cursor: 'pointer',
          }}
        >
          <h3>Flight {flight.id}</h3>
          {flight.routes.map((route: any, idx: number) => (
            <div key={idx}>
              <p>
                {route.origin} → {route.destination}
              </p>
              <p>Airline: {route.airline_name}</p>
              <p>Departure: {route.departure_time}</p>
            </div>
          ))}
        </div>
      ))}
      <button onClick={handleContinue}>Continue to Passenger Info</button>
    </div>
  );
}
```

### Step 3: Passenger Info Page

**File:** `pages/tour/order/passengers.tsx`

```typescript
import { useEffect, useState } from 'react';
import { useRouter } from 'next/router';
import apiClient from '@/lib/axios';

interface Passenger {
  first_name_en: string;
  last_name_en: string;
  first_name_fa: string;
  last_name_fa: string;
  date_of_birth: string;
  gender: 'MALE' | 'FEMALE' | 'M' | 'F' | 'آقا' | 'خانم';
  country_of_birth: string;
  passport_number: string;
  passport_expiry_date: string;
  passport_issuing_country: string;
  national_id_number: string;
}

export default function PassengerInfoPage() {
  const router = useRouter();
  const [bookingSummary, setBookingSummary] = useState(null);
  const [passengers, setPassengers] = useState<Passenger[]>([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    loadBookingSummary();
  }, []);

  const loadBookingSummary = async () => {
    setLoading(true);
    try {
      const response = await apiClient.get('/tour/booking/session/summary/');
      const summary = response.data;

      // Validate booking is complete
      if (!summary.is_complete || summary.missing_steps.length > 0) {
        alert('Please complete all booking steps first');
        router.push('/');
        return;
      }

      setBookingSummary(summary);

      // Initialize passengers array based on room configuration
      const totalAdults = summary.search_params.rooms.reduce(
        (sum: number, room: any) => sum + room.adults,
        0
      );
      const totalChildren = summary.search_params.rooms.reduce(
        (sum: number, room: any) => sum + room.children.length,
        0
      );

      setPassengers(
        Array(totalAdults + totalChildren)
          .fill(null)
          .map(() => ({
            first_name_en: '',
            last_name_en: '',
            first_name_fa: '',
            last_name_fa: '',
            date_of_birth: '',
            gender: 'MALE' as const,
            country_of_birth: '',
            passport_number: '',
            passport_expiry_date: '',
            passport_issuing_country: '',
            national_id_number: '',
          }))
      );
    } catch (error) {
      console.error('Failed to load booking summary:', error);
      router.push('/');
    } finally {
      setLoading(false);
    }
  };

  const updatePassenger = (index: number, field: string, value: string) => {
    const updated = [...passengers];
    updated[index] = { ...updated[index], [field]: value };
    setPassengers(updated);
  };

  const handleSubmit = async () => {
    // Validate all passenger fields
    for (const passenger of passengers) {
      const requiredFields = [
        'first_name_en',
        'last_name_en',
        'first_name_fa',
        'last_name_fa',
        'date_of_birth',
        'gender',
        'country_of_birth',
        'passport_number',
        'passport_expiry_date',
        'passport_issuing_country',
        'national_id_number',
      ];

      for (const field of requiredFields) {
        if (!passenger[field as keyof Passenger]) {
          alert(`Please fill all fields for passenger ${passengers.indexOf(passenger) + 1}`);
          return;
        }
      }
    }

    setSubmitting(true);
    try {
      // Save passenger info to session
      await apiClient.post('/tour/booking/session/passenger/save/', {
        passengers,
      });

      // Get updated summary with all booking data
      const summaryResponse = await apiClient.get('/tour/booking/session/summary/');
      const summary = summaryResponse.data;

      // Extract required fields for order creation
      const orderData = {
        package_id: summary.room.package_id,
        departure_id: summary.room.departure_id,
        hotel_option_id: summary.room.room_types[0].hotel_option_room_type_id,
        flight_option_ids: summary.flight.flight_option_ids,
        rooms: summary.search_params.rooms,
        passengers: summary.passenger.passengers,
        // Optional fields
        // phone_number: user.phone,
        // emergency_contact: {...},
        // notes: 'Special requests',
        // customer_type: 'INDIVIDUAL',
      };

      // Create order
      const orderResponse = await apiClient.post('/order/create/', orderData);
      const order = orderResponse.data;

      // Redirect to payment/confirmation page
      router.push(`/order/${order.id}/payment`);
    } catch (error: any) {
      console.error('Failed to create order:', error);
      if (error.response?.data?.error) {
        alert(error.response.data.error);
      } else {
        alert('Failed to create order. Please try again.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <div>Loading...</div>;

  return (
    <div>
      <h1>Passenger Information</h1>
      
      {/* Booking Summary */}
      {bookingSummary && (
        <div style={{ background: '#f5f5f5', padding: '15px', marginBottom: '20px' }}>
          <h3>Booking Summary</h3>
          <p>Hotel: {bookingSummary.room?.hotel_name}</p>
          <p>Price per night: {bookingSummary.room?.total_price} تومان</p>
          <p>Flights: {bookingSummary.flight?.flight_option_ids.length}</p>
        </div>
      )}

      {/* Passenger Forms */}
      <form>
        {passengers.map((passenger, index) => (
          <div key={index} style={{ border: '1px solid #ddd', padding: '15px', marginBottom: '20px' }}>
            <h3>Passenger {index + 1}</h3>
            
            <div>
              <label>First Name (English)</label>
              <input
                type="text"
                value={passenger.first_name_en}
                onChange={(e) => updatePassenger(index, 'first_name_en', e.target.value)}
                required
              />
            </div>

            <div>
              <label>Last Name (English)</label>
              <input
                type="text"
                value={passenger.last_name_en}
                onChange={(e) => updatePassenger(index, 'last_name_en', e.target.value)}
                required
              />
            </div>

            <div>
              <label>First Name (Persian)</label>
              <input
                type="text"
                value={passenger.first_name_fa}
                onChange={(e) => updatePassenger(index, 'first_name_fa', e.target.value)}
                required
              />
            </div>

            <div>
              <label>Last Name (Persian)</label>
              <input
                type="text"
                value={passenger.last_name_fa}
                onChange={(e) => updatePassenger(index, 'last_name_fa', e.target.value)}
                required
              />
            </div>

            <div>
              <label>Date of Birth</label>
              <input
                type="date"
                value={passenger.date_of_birth}
                onChange={(e) => updatePassenger(index, 'date_of_birth', e.target.value)}
                required
              />
            </div>

            <div>
              <label>Gender</label>
              <select
                value={passenger.gender}
                onChange={(e) => updatePassenger(index, 'gender', e.target.value)}
                required
              >
                <option value="MALE">Male</option>
                <option value="FEMALE">Female</option>
              </select>
            </div>

            <div>
              <label>Country of Birth</label>
              <input
                type="text"
                value={passenger.country_of_birth}
                onChange={(e) => updatePassenger(index, 'country_of_birth', e.target.value)}
                required
              />
            </div>

            <div>
              <label>Passport Number</label>
              <input
                type="text"
                value={passenger.passport_number}
                onChange={(e) => updatePassenger(index, 'passport_number', e.target.value)}
                required
              />
            </div>

            <div>
              <label>Passport Expiry Date</label>
              <input
                type="date"
                value={passenger.passport_expiry_date}
                onChange={(e) => updatePassenger(index, 'passport_expiry_date', e.target.value)}
                required
              />
            </div>

            <div>
              <label>Passport Issuing Country</label>
              <input
                type="text"
                value={passenger.passport_issuing_country}
                onChange={(e) => updatePassenger(index, 'passport_issuing_country', e.target.value)}
                required
              />
            </div>

            <div>
              <label>National ID Number</label>
              <input
                type="text"
                value={passenger.national_id_number}
                onChange={(e) => updatePassenger(index, 'national_id_number', e.target.value)}
                required
              />
            </div>
          </div>
        ))}

        <button type="button" onClick={handleSubmit} disabled={submitting}>
          {submitting ? 'Creating Order...' : 'Create Order'}
        </button>
      </form>
    </div>
  );
}
```

## Key Implementation Points

### 1. Always Use `withCredentials: true`

```typescript
// ✅ CORRECT
await apiClient.post('/api/endpoint', data);

// ❌ WRONG
await axios.post('/api/endpoint', data, {
  // Missing withCredentials
});
```

### 2. Recommended Order Creation Workflow

```typescript
// Step 1: Get summary
const summary = await apiClient.get('/tour/booking/session/summary/');

// Step 2: Extract data
const orderData = {
  package_id: summary.data.room.package_id,
  departure_id: summary.data.room.departure_id,
  hotel_option_id: summary.data.room.room_types[0].hotel_option_room_type_id,
  flight_option_ids: summary.data.flight.flight_option_ids,
  rooms: summary.data.search_params.rooms,
  passengers: summary.data.passenger.passengers,
};

// Step 3: Create order
const order = await apiClient.post('/order/create/', orderData);
```

### 3. Error Handling

```typescript
try {
  await apiClient.post('/order/create/', orderData);
} catch (error: any) {
  if (error.response?.status === 400) {
    // Validation error
    const errors = error.response.data;
    console.error('Validation errors:', errors);
  } else if (error.response?.status === 401) {
    // Unauthorized - redirect to login
    router.push('/login');
  } else {
    // Other errors
    alert('An error occurred. Please try again.');
  }
}
```

### 4. Loading States

Always show loading states during API calls:

```typescript
const [loading, setLoading] = useState(true);

useEffect(() => {
  const fetchData = async () => {
    setLoading(true);
    try {
      // API call
    } finally {
      setLoading(false);
    }
  };
  fetchData();
}, []);

if (loading) return <LoadingSpinner />;
```

## Testing Checklist

- [ ] Session persists after page refresh
- [ ] Room selection saves correctly
- [ ] Flight selection saves correctly
- [ ] Passenger info saves correctly
- [ ] Order creation works with summary workflow
- [ ] Error handling works correctly
- [ ] Authentication required for order creation
- [ ] Session cleared after successful order

## Common Issues & Solutions

### Issue: Cookies not being sent

**Solution:** Ensure `withCredentials: true` in axios config and CORS is configured on backend.

### Issue: Session data lost after refresh

**Solution:** Verify `SESSION_SAVE_EVERY_REQUEST = True` in Django settings.

### Issue: Order creation fails with missing fields

**Solution:** Ensure you're extracting all required fields from summary correctly.

### Issue: CORS errors

**Solution:** Verify `CORS_ALLOW_CREDENTIALS = True` and proper CORS headers on backend.

## Summary

✅ Use `withCredentials: true` for all API calls
✅ Follow the recommended workflow: summary → extract → create order
✅ Handle errors gracefully
✅ Show loading states
✅ Validate data on frontend (but trust backend validation)
✅ Clear UI feedback for user actions

For backend implementation details, see `SESSION_BOOKING_IMPLEMENTATION.md`.

