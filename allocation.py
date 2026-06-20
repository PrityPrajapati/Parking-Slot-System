import time

def find_best_parking_slot(db, lot_id, vehicle_type, duration_hours, vehicle_number, simulate_concurrency=False, transaction_id=None):
    """
    Implements the simplified parking slot allocation algorithm (Q5 Case Study).
    
    Algorithm Logic:
    1. Validate inputs (duration, vehicle number, vehicle type).
    2. Retrieve all active slots for the specified lot.
    3. Filter slots by matching vehicle type requirements:
       - EV vehicle MUST park in 'ev' slots (needs charging port).
       - SUV vehicle MUST park in 'suv' slots (requires larger space).
       - Compact vehicle PREFERS 'compact' slots, but can fallback to 'suv' slots if compact slots are fully occupied.
    4. Check availability status. Only slots with status == 'available' are considered.
    5. Prioritize slots: Sort slots by proximity score (slot number/label index; lower index = closer to entrance).
    6. Select the optimal slot.
    7. Atomically lock and reserve the slot via DB transactions.
    
    Returns a tuple of (success, message, booking, trace_logs).
    """
    trace_logs = []
    
    def log_trace(msg):
        trace_logs.append(msg)
    
    log_trace(f"Initiating Allocation Algorithm for Vehicle {vehicle_number} ({vehicle_type.upper()}).")
    log_trace(f"Target Lot: {lot_id}, Booking Duration: {duration_hours} hour(s).")
    
    # Step 1: Input Validation
    if not vehicle_number or len(vehicle_number.strip()) < 3:
        log_trace("Validation Error: Invalid vehicle plate number format.")
        return False, "Invalid vehicle plate number.", None, trace_logs
        
    if duration_hours <= 0 or duration_hours > 24:
        log_trace("Validation Error: Booking duration must be between 1 and 24 hours.")
        return False, "Invalid booking duration (must be 1-24 hours).", None, trace_logs
    
    # Step 2: Fetch slots
    all_slots = db.get_slots(lot_id=lot_id)
    log_trace(f"Retrieved {len(all_slots)} total slots from database for matching.")
    
    # Step 3: Filter by Vehicle Type
    compatible_slots = []
    for slot in all_slots:
        stype = slot["type"]
        if vehicle_type == "ev":
            # EV requires electric vehicle charger slot
            if stype == "ev":
                compatible_slots.append(slot)
        elif vehicle_type == "suv":
            # SUV requires larger SUV slot
            if stype == "suv":
                compatible_slots.append(slot)
        elif vehicle_type == "compact":
            # Compact can park in compact or SUV slots
            if stype in ["compact", "suv"]:
                compatible_slots.append(slot)
                
    log_trace(f"Found {len(compatible_slots)} compatible slots based on vehicle dimensions & charging needs.")
    
    # Step 4: Filter by Availability
    available_slots = [s for s in compatible_slots if s["status"] == "available"]
    log_trace(f"Found {len(available_slots)} currently 'available' compatible slots.")
    
    if not available_slots:
        log_trace("Allocation Failed: No compatible slots are currently vacant in this lot.")
        return False, f"No available slots matching {vehicle_type.upper()} type constraints.", None, trace_logs
        
    # Step 5: Prioritization (Proximity & Cost optimization)
    # Sort: 
    # - For compact vehicles: prioritize 'compact' slots over 'suv' slots (to preserve larger slots for SUVs).
    # - Then sort by label index (closer slots first).
    def sort_key(s):
        # Preference score: 0 for exact match, 1 for fallback, higher is worse
        pref = 0
        if vehicle_type == "compact" and s["type"] == "suv":
            pref = 1  # SUV slot is a fallback for compact
            
        # Extract slot number from label (e.g. "A-05" -> 5)
        try:
            slot_num = int(s["label"].split("-")[1])
        except Exception:
            slot_num = 999
            
        return (pref, slot_num)
        
    sorted_slots = sorted(available_slots, key=sort_key)
    best_slot = sorted_slots[0]
    log_trace(f"Prioritizing slot allocation: Sorted slots by occupancy preference and entrance proximity.")
    log_trace(f"Optimal Slot Selected: {best_slot['label']} (Type: {best_slot['type'].upper()}, Price: ₹{best_slot['price_per_hour']}/hr, Distance Score: Close)")
    
    # Step 6: Atomic Reservation
    log_trace(f"Initiating atomic lock reservation handler for Slot {best_slot['label']}.")
    success, message, booking = db.create_booking(
        slot_id=best_slot["id"],
        vehicle_number=vehicle_number,
        duration_hours=duration_hours,
        simulate_concurrency=simulate_concurrency,
        transaction_id=transaction_id
    )
    
    if success:
        log_trace(f"Lock successfully acquired. Transaction committed. Booking ID: {booking['booking_reference']}.")
        log_trace("Allocation Algorithm completed successfully.")
        return True, "Parking slot successfully allocated!", booking, trace_logs
    else:
        log_trace(f"Lock collision or slot allocation failed: {message}")
        log_trace("Allocation Algorithm aborted.")
        return False, message, None, trace_logs
