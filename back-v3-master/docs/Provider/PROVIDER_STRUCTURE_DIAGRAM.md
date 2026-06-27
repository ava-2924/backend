# Provider Hotel Offering Structure Diagram

## New Database Structure

```
┌─────────────────────────────────────────────────────────────┐
│                      Provider                               │
│  • name                                                     │
│  • description                                              │
│  • stars                                                    │
│  • contact_email, contact_phone, website                   │
└─────────────────────────────────────────────────────────────┘
                            │
                            │ has many
                            ▼
┌─────────────────────────────────────────────────────────────┐
│              ProviderHotelOffering                          │
│  • provider (FK)                                            │
│  • hotel (FK)                                               │
│  • start_date, end_date                                     │
│  • max_duration_nights                                      │
│  • services (JSON)                                          │
│  • commission_rate                                          │
│  • sponsored, is_active                                     │
│  • SEO fields                                               │
└─────────────────────────────────────────────────────────────┘
                            │
                            │ has many (NEW!)
                            ▼
┌─────────────────────────────────────────────────────────────┐
│        ProviderHotelOfferingRoomType (INTERMEDIATE)         │
│  • provider_hotel_offering (FK)                             │
│  • room_type (FK)                                           │
│  ├─ available_rooms                                         │
│  ├─ price_per_night                                         │
│  ├─ currency                                                │
│  ├─ meal_plan (RO/BB/HB/FB/AI)                             │
│  └─ refundable                                              │
└─────────────────────────────────────────────────────────────┘
                            │
                            │ links to
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                     RoomType                                │
│  • name (e.g., "Deluxe Double")                            │
│  • description                                              │
│  • capacity                                                 │
│  • bed_configuration                                        │
│  • room_amenities (JSON)                                    │
└─────────────────────────────────────────────────────────────┘
```

## Admin Panel Workflow

```
┌──────────────────────────────────────────────────────────────┐
│  1. Create ProviderHotelOffering                             │
│     ─────────────────────────────                            │
│     Provider: Agency ABC                                     │
│     Hotel: Grand Hotel Istanbul                              │
│     Start Date: 2025-05-02                                   │
│     End Date: 2025-05-04                                     │
│     Max Duration: 3 nights                                   │
│     Services: {"breakfast": true, "wifi": true}              │
│     Commission: 10%                                          │
└──────────────────────────────────────────────────────────────┘
                            │
                            │ then add
                            ▼
┌──────────────────────────────────────────────────────────────┐
│  2. Add Multiple Room Types (Inline)                         │
│     ────────────────────────────────                         │
│                                                              │
│  ┌────────────────────────────────────────────────────────┐ │
│  │ Room Type #1                                           │ │
│  │ ─────────────────                                      │ │
│  │ Room Type: Standard Twin                               │ │
│  │ Available: 10 rooms                                    │ │
│  │ Price: 5,000,000 تومان/night                          │ │
│  │ Currency: تومان                                        │ │
│  │ Meal Plan: BB (Bed & Breakfast)                        │ │
│  │ Refundable: ✓ Yes                                      │ │
│  └────────────────────────────────────────────────────────┘ │
│                                                              │
│  ┌────────────────────────────────────────────────────────┐ │
│  │ Room Type #2                                           │ │
│  │ ─────────────────                                      │ │
│  │ Room Type: Deluxe Double                               │ │
│  │ Available: 5 rooms                                     │ │
│  │ Price: 8,000,000 تومان/night                          │ │
│  │ Currency: تومان                                        │ │
│  │ Meal Plan: HB (Half Board)                             │ │
│  │ Refundable: ✓ Yes                                      │ │
│  └────────────────────────────────────────────────────────┘ │
│                                                              │
│  ┌────────────────────────────────────────────────────────┐ │
│  │ Room Type #3                                           │ │
│  │ ─────────────────                                      │ │
│  │ Room Type: Presidential Suite                          │ │
│  │ Available: 2 rooms                                     │ │
│  │ Price: 15,000,000 تومان/night                         │ │
│  │ Currency: تومان                                        │ │
│  │ Meal Plan: FB (Full Board)                             │ │
│  │ Refundable: ✗ No                                       │ │
│  └────────────────────────────────────────────────────────┘ │
│                                                              │
│  [+ Add another Room Type]                                   │
└──────────────────────────────────────────────────────────────┘
                            │
                            │ saves as
                            ▼
┌──────────────────────────────────────────────────────────────┐
│  3. Database Records Created                                 │
│     ────────────────────────                                 │
│                                                              │
│  1 x ProviderHotelOffering record                           │
│  3 x ProviderHotelOfferingRoomType records                  │
└──────────────────────────────────────────────────────────────┘
```

## API Response Example

When a user searches for hotels, the API returns:

```json
{
  "hotel": {
    "id": 1,
    "name": "Grand Hotel Istanbul",
    "city": "Istanbul",
    "stars": 5,
    "room_types": [
      {
        "id": 101,
        "name": "Standard Twin",
        "capacity": 2,
        "bed_configuration": "2 single beds",
        "available_rooms": 10,
        "price_per_night": 5000000,
        "currency": "تومان",
        "meal_plan": {
          "code": "BB",
          "display": "Bed & Breakfast"
        },
        "refundable": true,
        "total_price": {
          "base_price": 15000000,
          "price_per_night": 5000000,
          "nights": 3,
          "rooms": 1,
          "currency": "تومان"
        }
      },
      {
        "id": 102,
        "name": "Deluxe Double",
        "capacity": 2,
        "bed_configuration": "1 double bed",
        "available_rooms": 5,
        "price_per_night": 8000000,
        "currency": "تومان",
        "meal_plan": {
          "code": "HB",
          "display": "Half Board"
        },
        "refundable": true,
        "total_price": {
          "base_price": 24000000,
          "price_per_night": 8000000,
          "nights": 3,
          "rooms": 1,
          "currency": "تومان"
        }
      },
      {
        "id": 103,
        "name": "Presidential Suite",
        "capacity": 4,
        "bed_configuration": "1 king bed + sofa bed",
        "available_rooms": 2,
        "price_per_night": 15000000,
        "currency": "تومان",
        "meal_plan": {
          "code": "FB",
          "display": "Full Board"
        },
        "refundable": false,
        "total_price": {
          "base_price": 45000000,
          "price_per_night": 15000000,
          "nights": 3,
          "rooms": 1,
          "currency": "تومان"
        }
      }
    ]
  }
}
```

## Comparison: Before vs After

### BEFORE (Old Structure)
```
To offer 3 room types:
┌──────────────────────┐
│ ProviderHotelOffering│
│ • Hotel A            │
│ • Standard Twin      │  ← Separate record
│ • 5,000,000 تومان    │
└──────────────────────┘

┌──────────────────────┐
│ ProviderHotelOffering│
│ • Hotel A            │
│ • Deluxe Double      │  ← Separate record
│ • 8,000,000 تومان    │
└──────────────────────┘

┌──────────────────────┐
│ ProviderHotelOffering│
│ • Hotel A            │
│ • Suite              │  ← Separate record
│ • 15,000,000 تومان   │
└──────────────────────┘

= 3 separate offerings to manage
```

### AFTER (New Structure)
```
To offer 3 room types:
┌────────────────────────────────────────┐
│      ProviderHotelOffering             │
│      • Hotel A                         │
│      • 2025-05-02 to 2025-05-04        │
│                                        │
│      Room Types:                       │
│      ├─ Standard Twin (5M تومان, BB)  │
│      ├─ Deluxe Double (8M تومان, HB)  │
│      └─ Suite (15M تومان, FB)         │
└────────────────────────────────────────┘

= 1 offering with 3 room types
```

## Key Advantages

✅ **Centralized Management:** All room types for a hotel/date range in one place  
✅ **Individual Pricing:** Each room type has its own price and settings  
✅ **Flexible Meal Plans:** Different meal options per room type  
✅ **Granular Control:** Set refundability per room type  
✅ **Better UX:** Add/edit all room types in a single form  
✅ **Reduced Clutter:** Fewer records to manage in admin  

---

This structure allows you to easily manage hotel inventory with varying room types, prices, and conditions all within a single, organized offering!


