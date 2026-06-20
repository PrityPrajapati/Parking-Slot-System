import threading
import uuid
import time
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS

from database import Database
from allocation import find_best_parking_slot

app = Flask(__name__, 
            static_folder="static", 
            template_folder="templates")
CORS(app)

# Initialize single global database instance
db = Database()

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/api/lots", methods=["GET"])
def get_lots():
    return jsonify(db.get_lots())

@app.route("/api/slots", methods=["GET"])
def get_slots():
    lot_id = request.args.get("lot_id")
    return jsonify(db.get_slots(lot_id))

@app.route("/api/bookings", methods=["GET"])
def get_bookings():
    return jsonify(db.get_bookings())

@app.route("/api/logs", methods=["GET"])
def get_logs():
    return jsonify(db.get_logs())

@app.route("/api/dashboard/stats", methods=["GET"])
def get_stats():
    slots = db.get_slots()
    bookings = db.get_bookings()
    
    total_slots = len(slots)
    available_slots = len([s for s in slots if s["status"] == "available"])
    reserved_slots = len([s for s in slots if s["status"] == "reserved"])
    occupied_slots = len([s for s in slots if s["status"] == "occupied"])
    
    total_revenue = sum(b["total_price"] for b in bookings if b["status"] in ["confirmed", "checked_in", "completed"])
    occupancy_rate = round(((total_slots - available_slots) / total_slots) * 100, 1) if total_slots > 0 else 0
    
    active_sensors = total_slots # Every slot has a simulated sensor
    online_sensors = len(slots) # All simulated sensors online
    
    return jsonify({
        "total_slots": total_slots,
        "available_slots": available_slots,
        "reserved_slots": reserved_slots,
        "occupied_slots": occupied_slots,
        "total_revenue": round(total_revenue, 2),
        "occupancy_rate": occupancy_rate,
        "active_sensors": active_sensors,
        "online_sensors": online_sensors
    })

@app.route("/api/bookings/create", methods=["POST"])
def create_booking():
    data = request.json or {}
    slot_id = data.get("slot_id")
    lot_id = data.get("lot_id")
    vehicle_number = data.get("vehicle_number")
    vehicle_type = data.get("vehicle_type", "compact")
    duration_hours = int(data.get("duration_hours", 1))
    simulate_concurrency = data.get("simulate_concurrency", False)
    
    # If user specifies a slot, directly reserve it. Otherwise run allocation algorithm.
    if slot_id:
        success, message, booking = db.create_booking(
            slot_id=slot_id, 
            vehicle_number=vehicle_number, 
            duration_hours=duration_hours,
            simulate_concurrency=simulate_concurrency
        )
        return jsonify({
            "success": success,
            "message": message,
            "booking": booking
        }), 200 if success else 400
    else:
        if not lot_id:
            return jsonify({"success": False, "message": "Missing lot_id or slot_id."}), 400
        
        success, message, booking, trace = find_best_parking_slot(
            db=db,
            lot_id=lot_id,
            vehicle_type=vehicle_type,
            duration_hours=duration_hours,
            vehicle_number=vehicle_number,
            simulate_concurrency=simulate_concurrency
        )
        return jsonify({
            "success": success,
            "message": message,
            "booking": booking,
            "trace": trace
        }), 200 if success else 400

@app.route("/api/slots/sensor", methods=["POST"])
def update_sensor():
    data = request.json or {}
    slot_id = data.get("slot_id")
    is_occupied = data.get("is_occupied", False)
    
    if not slot_id:
        return jsonify({"success": False, "message": "slot_id is required."}), 400
        
    success, message = db.update_sensor_state(slot_id, is_occupied)
    return jsonify({
        "success": success,
        "message": message
    }), 200 if success else 400

@app.route("/api/slots/add", methods=["POST"])
def add_slot():
    data = request.json or {}
    lot_id = data.get("lot_id")
    label = data.get("label")
    slot_type = data.get("type", "compact")
    price_per_hour = data.get("price_per_hour")
    sensor_id = data.get("sensor_id")
    
    if not lot_id or not label or not price_per_hour or not sensor_id:
        return jsonify({"success": False, "message": "Missing required slot parameters."}), 400
        
    try:
        price = float(price_per_hour)
    except ValueError:
        return jsonify({"success": False, "message": "Price must be a valid number."}), 400
        
    success, message = db.add_slot(
        lot_id=lot_id,
        label=label,
        slot_type=slot_type,
        price_per_hour=price,
        sensor_id=sensor_id
    )
    
    return jsonify({
        "success": success,
        "message": message
    }), 200 if success else 400

@app.route("/api/system/reset", methods=["POST"])
def reset_system():
    success = db.reset_system()
    return jsonify({"success": success, "message": "System state reset successfully."})

@app.route("/api/algorithm/simulate", methods=["POST"])
def simulate_algorithm():
    data = request.json or {}
    lot_id = data.get("lot_id")
    vehicle_type = data.get("vehicle_type", "compact")
    duration_hours = int(data.get("duration_hours", 1))
    vehicle_number = data.get("vehicle_number", "TEST-999")
    
    # We do a trial run WITHOUT saving it to DB (or we save and discard, or we just run the matching part)
    # To keep it simple, we run find_best_parking_slot but we don't save booking if it's just dry-run.
    # Wait, let's add a dry_run parameter to allocation or just simulate a reservation then immediately release/delete it.
    # Alternatively, we can let them run the ACTUAL allocation algorithm sandbox in the UI. If it reserves, they see it on the map!
    # Yes, running the actual allocation and showing the result on the map makes it much more interactive.
    if not lot_id:
        return jsonify({"success": False, "message": "lot_id is required."}), 400
        
    success, message, booking, trace = find_best_parking_slot(
        db=db,
        lot_id=lot_id,
        vehicle_type=vehicle_type,
        duration_hours=duration_hours,
        vehicle_number=vehicle_number
    )
    return jsonify({
        "success": success,
        "message": message,
        "booking": booking,
        "trace": trace
    })

@app.route("/api/concurrency/test", methods=["POST"])
def test_concurrency():
    data = request.json or {}
    slot_id = data.get("slot_id")
    
    if not slot_id:
        return jsonify({"success": False, "message": "slot_id is required for lock demonstration."}), 400
        
    slot = db.get_slot(slot_id)
    if not slot:
        return jsonify({"success": False, "message": "Slot not found."}), 404
        
    if slot["status"] != "available":
        return jsonify({"success": False, "message": "Slot must be AVAILABLE to run concurrency simulation."}), 400
        
    # We will spawn two threads that try to book this slot simultaneously.
    # Thread 1: Starts reservation, has simulated delay of 1.5s.
    # Thread 2: Starts reservation 0.2s later. It should hit the lock, wait, and fail (lock timeout) or get rejected because status changed.
    
    results = {}
    tx1_id = "TX-ALPHA"
    tx2_id = "TX-BETA"
    
    db.add_log("Concurrency Sim", f"Starting concurrency simulation on Slot {slot['label']}.", "warning")
    
    def run_tx1():
        success, message, booking = db.create_booking(
            slot_id=slot_id,
            vehicle_number="CAR-ALPHA",
            duration_hours=2,
            simulate_concurrency=True,
            transaction_id=tx1_id
        )
        results["tx1"] = {"success": success, "message": message, "booking": booking}

    def run_tx2():
        # Sleep short delay so Thread 1 definitely acquires the lock first
        time.sleep(0.3)
        success, message, booking = db.create_booking(
            slot_id=slot_id,
            vehicle_number="CAR-BETA",
            duration_hours=3,
            simulate_concurrency=False,
            transaction_id=tx2_id
        )
        results["tx2"] = {"success": success, "message": message, "booking": booking}

    thread1 = threading.Thread(target=run_tx1)
    thread2 = threading.Thread(target=run_tx2)
    
    thread1.start()
    thread2.start()
    
    # Wait for both to finish
    thread1.join()
    thread2.join()
    
    db.add_log("Concurrency Sim", f"Concurrency simulation finished on Slot {slot['label']}.", "info")
    
    return jsonify({
        "success": True,
        "results": results,
        "slot_label": slot["label"]
    })

@app.route("/api/system/db-status", methods=["GET"])
def db_status():
    # Hide password from output
    clean_config = db.mysql_config.copy()
    if clean_config.get("password"):
        clean_config["password"] = "********"
    else:
        clean_config["password"] = "(none)"
        
    return jsonify({
        "connected": db.use_mysql,
        "config": clean_config,
        "error": db.db_error
    })

@app.route("/api/system/db-config", methods=["POST"])
def db_config():
    data = request.json or {}
    config = {
        "host": data.get("host", "localhost"),
        "user": data.get("user", "root"),
        "password": data.get("password", ""),
        "port": int(data.get("port", 3306)),
        "database": data.get("database", "parksmart")
    }
    
    success, message = db.connect_mysql(config)
    return jsonify({
        "success": success,
        "message": message
    })

if __name__ == "__main__":
    # Start server
    app.run(host="0.0.0.0", port=5001, debug=True)
