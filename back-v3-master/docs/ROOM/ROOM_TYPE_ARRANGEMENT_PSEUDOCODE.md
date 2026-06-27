# Room Type Arrangements Calculation - Pseudocode

This document explains how room type arrangements are calculated for hotel room types in the tour system.

## Overview

The system calculates room arrangements based on:
- Room capacity (number of people the room can accommodate)
- Maximum adults, children, and infants allowed
- Extra bed availability and pricing
- Guest ages and preferences (children with/without bed)

---

## Function 1: Generate Room Arrangements

**Purpose**: Generate all feasible room arrangements for a given room option (without user request).

### Input Parameters:
```
room_option:
  - max_adults: Maximum number of adults allowed
  - max_children: Maximum number of children allowed
  - max_infants: Maximum number of infants allowed
  - extra_bed_possible: Boolean indicating if extra bed is available
  - room_type.capacity: Room capacity (1, 2, 3, etc.)
```

### Algorithm:

```
FUNCTION generate_room_arrangements(room_option):
  
  // Step 1: Extract constraints from room_option
  max_adults = room_option.max_adults OR 0
  max_children = room_option.max_children OR 0
  max_infants = room_option.max_infants OR 0
  extra_bed_available = room_option.extra_bed_possible (boolean)
  room_capacity = room_option.room_type.capacity OR 0
  
  // Step 2: Calculate maximum children configurations
  // Children with bed: max_children + 1 if extra bed is possible
  max_children_with_bed = max_children + (1 IF extra_bed_available ELSE 0)
  
  // Children without bed: Conservative default of 1 (sharing policy)
  max_children_without_bed = 1
  
  // Step 3: Early exit if no adults allowed
  IF max_adults <= 0:
    RETURN empty array []
  
  arrangements = []
  
  // Step 4: Special handling for single-bed rooms (capacity == 1)
  IF room_capacity == 1:
    adults_min = 1
    adults_max = MIN(1, max_adults)  // Exactly 1 adult for single bed
    
    // Child with bed only possible if extra bed is available
    children_with_bed_max = 1 IF (extra_bed_available AND max_children_with_bed > 0) ELSE 0
    children_without_bed_max = 1  // At most one child can share without bed
    infants_max = MIN(1, max_infants)  // Restrict to one infant
    
    // Generate all combinations for single-bed room
    FOR adults = adults_min TO adults_max:
      FOR children_with_bed = 0 TO children_with_bed_max:
        FOR children_without_bed = 0 TO children_without_bed_max:
          FOR infants = 0 TO infants_max:
            arrangements.APPEND({
              adults: adults,
              children_with_bed: children_with_bed,
              children_without_bed: children_without_bed,
              infants: infants
            })
    
    RETURN arrangements
  
  // Step 5: Default handling for rooms with capacity >= 2 (or unknown)
  FOR adults = 1 TO max_adults:
    FOR children_with_bed = 0 TO max_children_with_bed:
      FOR children_without_bed = 0 TO max_children_without_bed:
        FOR infants = 0 TO max_infants:
          arrangements.APPEND({
            adults: adults,
            children_with_bed: children_with_bed,
            children_without_bed: children_without_bed,
            infants: infants
          })
  
  RETURN arrangements

END FUNCTION
```

### Output Format:
```json
[
  {
    "adults": 2,
    "children_with_bed": 1,
    "children_without_bed": 0,
    "infants": 1
  },
  ...
]
```

---

## Function 2: Generate Specific Room Options (Based on User Request)

**Purpose**: Generate specific room options with pricing based on user's actual room request.

### Input Parameters:
```
room_request:
  - adults: Number of adults
  - children: Array of children with ages [{"age": 5}, {"age": 8}]
  - children_without_bed: Optional count of children without bed

room_options: Array of available room options
tour_hotel: Hotel configuration with pricing
nights: Number of nights
```

### Algorithm:

```
FUNCTION generate_specific_room_options(room_request, room_options, tour_hotel, nights):
  
  // Step 1: Extract user request details
  adults_req = room_request.adults OR 0
  children = room_request.children OR []
  children_without_bed_req = room_request.children_without_bed OR 0
  
  // Step 2: Get pricing from tour_hotel
  child_with_bed_price = tour_hotel.child_with_bed_price OR 0
  child_no_bed_price = tour_hotel.child_no_bed_price OR 0
  infant_price = tour_hotel.infant_price OR 0
  infant_free = tour_hotel.infant_free (boolean)
  
  // Step 3: Categorize children by age
  infants_ages = []        // Age <= 2
  child_ages_optional = [] // Ages 3-5: can choose bed or not
  child_ages_required = [] // Ages 6+: must have bed
  
  FOR EACH child IN children:
    age = child.age OR 0
    IF age <= 2:
      infants_ages.APPEND(age)
    ELSE IF age >= 6:
      child_ages_required.APPEND(age)
    ELSE:  // 3 <= age <= 5
      child_ages_optional.APPEND(age)
  
  // Step 4: Count guests by category
  total_infants = LENGTH(infants_ages)
  total_optional_children = LENGTH(child_ages_optional)
  total_required_children = LENGTH(child_ages_required)
  total_children = total_optional_children + total_required_children
  
  // Step 5: Separate optional children into with/without bed
  children_without_bed_count = MIN(children_without_bed_req, total_optional_children)
  children_with_bed_count = total_required_children + 
                           (total_optional_children - children_without_bed_count)
  
  result_options = []
  
  // Step 6: Process each available room option
  FOR EACH room_option IN room_options:
    room_type = room_option.room_type
    room_capacity = room_type.capacity OR 0
    base_price = room_option.price_per_night
    extra_bed_possible = room_option.extra_bed_possible
    extra_bed_price = room_option.extra_bed_price OR 0
    
    // OPTION 1 & 2: Single-bed rooms (capacity == 1)
    IF room_capacity == 1 AND adults_req == 1:
      total_guests = total_children + total_infants
      
      IF total_guests > 0:
        
        // Option 1a: Child/infant with bed (using extra bed)
        IF extra_bed_possible:
          IF (children_with_bed_count > 0 OR 
              (total_children > 0 AND children_without_bed_count == 0 AND children_without_bed_req == 0) OR
              (total_infants > 0 AND children_without_bed_req == 0)):
            
            arrangement = {
              adults: 1,
              children_with_bed: MIN(children_with_bed_count, 1) IF total_children > 0 ELSE 0,
              children_without_bed: 0,
              infants: total_infants
            }
            
            price_per_night = base_price + extra_bed_price
            total_price = price_per_night * nights
            
            result_options.APPEND({
              room_option: room_option,
              room_type: room_type,
              arrangement: arrangement,
              total_price: total_price,
              price_per_night: price_per_night,
              description: "Single-bed room with extra bed"
            })
        
        // Option 1b: Child/infant without bed
        IF (children_without_bed_count > 0 OR 
            total_infants > 0 OR 
            (total_children == total_optional_children AND total_optional_children > 0)):
          
          arrangement = {
            adults: 1,
            children_with_bed: 0,
            children_without_bed: MIN(children_without_bed_count, 1) IF total_children > 0 ELSE 0,
            infants: total_infants
          }
          
          IF total_infants > 0:
            guest_price = 0 IF infant_free ELSE infant_price
          ELSE:
            guest_price = child_no_bed_price
          
          price_per_night = base_price + guest_price
          total_price = price_per_night * nights
          
          result_options.APPEND({
            room_option: room_option,
            room_type: room_type,
            arrangement: arrangement,
            total_price: total_price,
            price_per_night: price_per_night,
            description: "Single-bed room with child without bed"
          })
    
    // OPTIONS 3-5: Rooms with capacity >= 2
    IF room_capacity >= 2:
      
      // Option 3: Treat children as adults (using room capacity only)
      total_occupants_as_adults = adults_req + total_children
      
      IF total_occupants_as_adults <= room_capacity AND 
         total_occupants_as_adults <= room_option.max_adults:
        
        arrangement = {
          adults: adults_req + total_children,
          children_with_bed: 0,
          children_without_bed: 0,
          infants: total_infants
        }
        
        price_per_night = base_price
        total_price = price_per_night * nights
        
        result_options.APPEND({
          room_option: room_option,
          room_type: room_type,
          arrangement: arrangement,
          total_price: total_price,
          price_per_night: price_per_night,
          description: "Room using capacity only"
        })
      
      // Option 4: Room with extra bed(s) for children with bed
      IF extra_bed_possible AND children_with_bed_count > 0 AND adults_req <= room_capacity:
        
        arrangement = {
          adults: adults_req,
          children_with_bed: children_with_bed_count,
          children_without_bed: children_without_bed_count,
          infants: total_infants
        }
        
        price_per_night = base_price + (extra_bed_price * children_with_bed_count)
        
        IF total_infants > 0 AND NOT infant_free:
          price_per_night = price_per_night + (infant_price * total_infants)
        
        total_price = price_per_night * nights
        
        result_options.APPEND({
          room_option: room_option,
          room_type: room_type,
          arrangement: arrangement,
          total_price: total_price,
          price_per_night: price_per_night,
          description: "Room with extra bed(s)"
        })
      
      // Option 5: Room with children without bed (sharing)
      IF (children_without_bed_count > 0 OR total_infants > 0) AND adults_req <= room_capacity:
        
        arrangement = {
          adults: adults_req,
          children_with_bed: children_with_bed_count,
          children_without_bed: children_without_bed_count,
          infants: total_infants
        }
        
        child_price = child_no_bed_price * children_without_bed_count
        infant_price_total = 0 IF infant_free ELSE (infant_price * total_infants)
        
        price_per_night = base_price + child_price + infant_price_total
        total_price = price_per_night * nights
        
        result_options.APPEND({
          room_option: room_option,
          room_type: room_type,
          arrangement: arrangement,
          total_price: total_price,
          price_per_night: price_per_night,
          description: "Room with children without bed"
        })
  
  // Step 7: Remove duplicate options
  unique_options = []
  seen_keys = SET()
  
  FOR EACH opt IN result_options:
    key = (opt.room_option.id, 
           opt.arrangement.adults,
           opt.arrangement.children_with_bed,
           opt.arrangement.children_without_bed,
           opt.arrangement.infants)
    
    IF key NOT IN seen_keys:
      seen_keys.ADD(key)
      unique_options.APPEND(opt)
  
  RETURN unique_options

END FUNCTION
```

---

## Function 3: Match User Request to Arrangement

**Purpose**: Check if a user's room request can fit within a generated arrangement.

### Algorithm:

```
FUNCTION room_request_matches_arrangement(room_request, arrangement):
  
  // Step 1: Extract request details
  adults_req = room_request.adults OR 0
  children = room_request.children OR []
  
  // Step 2: Categorize children by age
  infants_req = 0
  optional_children = 0  // Ages 3-5
  must_bed_children = 0  // Ages 6+
  
  FOR EACH child IN children:
    age = child.age OR 0
    IF age <= 2:
      infants_req = infants_req + 1
    ELSE IF age >= 6:
      must_bed_children = must_bed_children + 1
    ELSE:  // 3 <= age <= 5
      optional_children = optional_children + 1
  
  // Step 3: Apply user's preference for children without bed
  children_without_bed_req = room_request.children_without_bed OR 0
  children_without_bed_req = MIN(children_without_bed_req, optional_children)
  
  // Step 4: Calculate children with bed requirement
  children_with_bed_req = must_bed_children + 
                         MAX(0, optional_children - children_without_bed_req)
  
  // Step 5: Check if request fits arrangement (allowing underfill)
  RETURN (
    adults_req <= arrangement.adults AND
    children_with_bed_req <= arrangement.children_with_bed AND
    children_without_bed_req <= arrangement.children_without_bed AND
    infants_req <= arrangement.infants
  )

END FUNCTION
```

---

## Key Business Rules

### Age Categorization:
- **Infants**: Age ≤ 2
- **Optional Bed Children**: Age 3-5 (can choose with/without bed)
- **Required Bed Children**: Age ≥ 6 (must have bed)

### Room Capacity Handling:
1. **Single-bed rooms (capacity = 1)**:
   - Exactly 1 adult required
   - Maximum 1 child/infant (with or without bed)
   - Extra bed allows child with bed option

2. **Multi-bed rooms (capacity ≥ 2)**:
   - Multiple arrangement options available
   - Can treat children as adults (using room capacity)
   - Can add extra beds for children
   - Can have children without bed (sharing)

### Pricing Logic:
- **Base price**: Room's `price_per_night`
- **Extra bed**: Additional `extra_bed_price` per extra bed
- **Child with bed**: Uses extra bed pricing
- **Child without bed**: Uses `child_no_bed_price`
- **Infant**: Uses `infant_price` (may be free if `infant_free = true`)

### Constraints:
- At least 1 adult per room
- Maximum children with bed = `max_children` + 1 (if extra bed available)
- Maximum children without bed = 1 (conservative sharing policy)
- Maximum infants = `max_infants`

---

## Example Flow

### Example 1: Single-bed Room
```
Input:
  room_option: {max_adults: 1, max_children: 1, max_infants: 1, extra_bed_possible: true}
  room_capacity: 1
  user_request: {adults: 1, children: [{"age": 5}]}

Generated Arrangements:
  - {adults: 1, children_with_bed: 1, children_without_bed: 0, infants: 0}  // With extra bed
  - {adults: 1, children_with_bed: 0, children_without_bed: 1, infants: 0}  // Without bed
```

### Example 2: Double Room
```
Input:
  room_option: {max_adults: 2, max_children: 2, max_infants: 1, extra_bed_possible: true}
  room_capacity: 2
  user_request: {adults: 2, children: [{"age": 7}, {"age": 4}]}

Generated Arrangements:
  - {adults: 4, children_with_bed: 0, children_without_bed: 0, infants: 0}  // Using capacity (children as adults)
  - {adults: 2, children_with_bed: 2, children_without_bed: 0, infants: 0}  // With 2 extra beds
  - {adults: 2, children_with_bed: 1, children_without_bed: 1, infants: 0}  // One with bed, one without
```

---

## Summary

The room arrangement calculation system:
1. **Generates all possible arrangements** for a room option based on constraints
2. **Filters to specific options** based on user's actual request with pricing
3. **Matches user requests** to available arrangements
4. **Handles special cases** like single-bed rooms and age-based bed requirements
5. **Calculates accurate pricing** including extra beds and child/infant charges


