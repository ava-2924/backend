# Room Arrangement Validation Rules

This document describes the validation rules for room arrangements in the Hotel Search API and Room Options API.

## Overview

The validation rules ensure that room booking requests comply with the following constraints:
- Age restrictions for children
- Maximum number of adults per room
- Maximum number of children per room
- Maximum number of rooms per booking
- Maximum total guests across all rooms

## Validation Rules

### 1. Children Age Validation

**Rule**: Children age must be between **0 and 12** (inclusive).

**Location**: `ChildSerializer.age` field

**Example**:
```json
{
  "children": [
    {"age": 5},   // ✅ Valid
    {"age": 12},  // ✅ Valid
    {"age": 13}   // ❌ Invalid - exceeds maximum age
  ]
}
```

**Error Message**: 
```
"age": ["Ensure this value is less than or equal to 12."]
```

---

### 2. Adults Per Room Validation

**Rule**: Maximum **4 adults** allowed per room.

**Location**: `RoomSerializer.adults` field

**Example**:
```json
{
  "adults": 2,    // ✅ Valid
  "adults": 4,    // ✅ Valid
  "adults": 5     // ❌ Invalid - exceeds maximum
}
```

**Error Message**: 
```
"adults": ["Ensure this value is less than or equal to 4."]
```

---

### 3. Children Per Room Validation

**Rule**: Maximum **2 children** allowed per room.

**Location**: `RoomSerializer.children` field

**Example**:
```json
{
  "children": [
    {"age": 5}           // ✅ Valid - 1 child
  ],
  "children": [
    {"age": 5},
    {"age": 8}           // ✅ Valid - 2 children
  ],
  "children": [
    {"age": 5},
    {"age": 8},
    {"age": 10}          // ❌ Invalid - exceeds maximum (3 children)
  ]
}
```

**Error Message**: 
```
"children": ["Ensure this field has no more than 2 elements."]
```

---

### 4. Total Rooms Per Booking Validation

**Rule**: Maximum **6 rooms** allowed per booking.

**Location**: `TourHotelSearchRequestSerializer.rooms` and `HotelRoomsRequestSerializer.rooms` fields

**Example**:
```json
{
  "rooms": [
    {"adults": 2, "children": []},
    {"adults": 2, "children": []},
    {"adults": 2, "children": []},
    {"adults": 2, "children": []},
    {"adults": 2, "children": []},
    {"adults": 2, "children": []}  // ✅ Valid - 6 rooms
  ]
}
```

```json
{
  "rooms": [
    // ... 6 rooms ...
    {"adults": 2, "children": []}  // ❌ Invalid - exceeds maximum (7 rooms)
  ]
}
```

**Error Message**: 
```
"rooms": ["Maximum 6 rooms allowed per booking."]
```

---

### 5. Total Guests Validation

**Rule**: Total number of guests (adults + children) across **all rooms** cannot exceed **10**.

**Location**: `TourHotelSearchRequestSerializer.validate()` and `HotelRoomsRequestSerializer.validate()` methods

**Calculation**: 
```
Total Guests = Sum of all adults + Sum of all children
```

**Example - Valid**:
```json
{
  "rooms": [
    {"adults": 2, "children": [{"age": 5}]},      // 3 guests
    {"adults": 2, "children": [{"age": 8}]},      // 3 guests
    {"adults": 2, "children": []},                 // 2 guests
    {"adults": 2, "children": []}                  // 2 guests
  ]
}
// Total: 3 + 3 + 2 + 2 = 10 guests ✅ Valid
```

**Example - Invalid**:
```json
{
  "rooms": [
    {"adults": 4, "children": [{"age": 5}]},      // 5 guests
    {"adults": 4, "children": [{"age": 8}]},      // 5 guests
    {"adults": 2, "children": []}                  // 2 guests
  ]
}
// Total: 5 + 5 + 2 = 12 guests ❌ Invalid - exceeds maximum
```

**Error Message**: 
```
"rooms": ["Total number of guests (adults + children) cannot exceed 10. Current total: 12"]
```

---

## API Endpoints

### 1. Hotel Search API

**Endpoint**: `POST /api/tour/hotels/search/`

**Request Body**:
```json
{
  "origin": "string",
  "destination": "string",
  "departure_date": "1404-09-10",
  "rooms": [
    {
      "adults": 2,
      "children": [
        {"age": 5},
        {"age": 8}
      ]
    }
  ],
  "amenities": {},
  "min_rating": 0,
  "sort_by_price": "low_to_high"
}
```

**Validation**: All rules apply

---

### 2. Room Options API

**Endpoint**: `POST /api/tour/hotels/rooms/`

**Request Body**:
```json
{
  "hotel_ids": [1, 2, 3],
  "rooms": [
    {
      "adults": 2,
      "children": [
        {"age": 5}
      ]
    }
  ]
}
```

**Validation**: All rules apply

---

## Validation Summary Table

| Constraint | Limit | Validation Level |
|------------|-------|------------------|
| Children Age | 0-12 | Field Level |
| Adults per Room | Max 4 | Field Level + Method |
| Children per Room | Max 2 | Field Level + Method |
| Total Rooms | Max 6 | Field Level + Method |
| Total Guests (All Rooms) | Max 10 | Method Level |

---

## Implementation Details

### Serializers

1. **ChildSerializer**
   - Field: `age` (IntegerField)
   - Validation: `min_value=0, max_value=12`

2. **RoomSerializer**
   - Field: `adults` (IntegerField)
     - Validation: `min_value=1, max_value=4`
   - Field: `children` (ListField)
     - Validation: `max_length=2`
   - Method: `validate()` - Additional room-level checks

3. **TourHotelSearchRequestSerializer**
   - Field: `rooms` (ListField)
     - Validation: `min_length=1, max_length=6`
   - Method: `validate()` - Total guests validation

4. **HotelRoomsRequestSerializer**
   - Field: `rooms` (ListField)
     - Validation: `min_length=1, max_length=6`
   - Method: `validate()` - Total guests validation

---

## Error Response Format

When validation fails, the API returns a `400 Bad Request` response with detailed error messages:

```json
{
  "rooms": [
    {
      "adults": ["Ensure this value is less than or equal to 4."]
    },
    {
      "children": ["Ensure this field has no more than 2 elements."]
    }
  ]
}
```

Or for serializer-level validation:

```json
{
  "rooms": ["Total number of guests (adults + children) cannot exceed 10. Current total: 12"]
}
```

---

## Testing Examples

### Valid Request Example
```json
{
  "origin": "Tehran",
  "destination": "Dubai",
  "departure_date": "1404-09-10",
  "rooms": [
    {
      "adults": 2,
      "children": [{"age": 5}]
    },
    {
      "adults": 2,
      "children": [{"age": 8}]
    },
    {
      "adults": 2,
      "children": []
    }
  ]
}
// Total: 2+1 + 2+1 + 2+0 = 8 guests ✅ Valid
// Total rooms: 3 ✅ Valid
```

### Invalid Request Examples

**Too many adults in one room**:
```json
{
  "rooms": [
    {
      "adults": 5,  // ❌ Exceeds maximum of 4
      "children": []
    }
  ]
}
```

**Too many children in one room**:
```json
{
  "rooms": [
    {
      "adults": 2,
      "children": [
        {"age": 5},
        {"age": 8},
        {"age": 10}  // ❌ Exceeds maximum of 2 children
      ]
    }
  ]
}
```

**Too many rooms**:
```json
{
  "rooms": [
    // ... 7 rooms ...  // ❌ Exceeds maximum of 6 rooms
  ]
}
```

**Too many total guests**:
```json
{
  "rooms": [
    {"adults": 4, "children": [{"age": 5}]},  // 5 guests
    {"adults": 4, "children": [{"age": 8}]},  // 5 guests
    {"adults": 2, "children": []}             // 2 guests
  ]
}
// Total: 12 guests ❌ Exceeds maximum of 10
```

**Invalid child age**:
```json
{
  "rooms": [
    {
      "adults": 2,
      "children": [
        {"age": 13}  // ❌ Exceeds maximum age of 12
      ]
    }
  ]
}
```

---

## Notes

- All validations are enforced at both field level and serializer level for maximum reliability
- Field-level validations provide immediate feedback during deserialization
- Serializer-level validations (`validate()` methods) ensure cross-field constraints are met
- Error messages are descriptive and include the current value when applicable
- The validation rules apply consistently across both Hotel Search API and Room Options API

---

## Related Files

- `tour/api/serializers.py` - Contains all serializer definitions and validation logic
- `tour/api/views.py` - Contains the API view implementations

---

**Last Updated**: 2024
**Version**: 1.0

