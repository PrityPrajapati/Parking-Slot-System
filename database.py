import time
import uuid
import threading
from datetime import datetime
import mysql.connector
from mysql.connector import pooling

class Database:
    def __init__(self):
        # Local state fallback locks
        self.lock = threading.Lock()
        self.slot_locks = {}  # In-memory per-slot locks (used in fallback mode)
        
        # In-memory database variables (fallback mode)
        self.lots = {}
        self.slots = {}
        self.bookings = {}
        self.logs = []
        
        # MySQL Connection variables
        self.use_mysql = False
        self.db_pool = None
        self.db_error = None
        
        # Default configuration properties
        self.mysql_config = {
            "host": "localhost",
            "user": "root",
            "password": "",
            "port": 3306,
            "database": "parksmart"
        }

        # Seed in-memory structures in case fallback is triggered
        self._seed_in_memory_data()
        
        # Attempt MySQL Connection on boot
        self.connect_mysql(self.mysql_config)

    def connect_mysql(self, config):
        """
        Attempts connection to the MySQL Server.
        Creates database and tables if they do not exist and seeds initial records.
        """
        self.mysql_config = config
        self.db_error = None
        
        try:
            # Step 1: Connect to MySQL Server (without database selection)
            # to verify credentials and ensure DB exists
            test_conn = mysql.connector.connect(
                host=config["host"],
                user=config["user"],
                password=config["password"],
                port=int(config["port"]),
                connect_timeout=3
            )
            cursor = test_conn.cursor()
            
            # Step 2: Create DB if not exist
            db_name = config["database"]
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{db_name}`")
            test_conn.close()
            
            # Step 3: Initialize Connection Pool
            pool_config = {
                "pool_name": "parksmart_pool",
                "pool_size": 5,
                "host": config["host"],
                "user": config["user"],
                "password": config["password"],
                "port": int(config["port"]),
                "database": db_name,
                "autocommit": False  # Disable autocommit to handle locking transactions manually
            }
            
            # Drop old pool if exists
            self.db_pool = pooling.MySQLConnectionPool(**pool_config)
            
            # Step 4: Perform Migrations / Schema Check
            self._run_migrations()
            
            self.use_mysql = True
            self.add_log("Database Coordinator", "MySQL Database Connection established. Pooling active.", "success")
            return True, "Connected to MySQL successfully and migrated tables."
            
        except Exception as e:
            self.use_mysql = False
            self.db_error = str(e)
            self.add_log("Database Coordinator", f"MySQL Connection failed: {self.db_error}. Falling back to In-Memory storage.", "warning")
            return False, f"Could not connect to MySQL: {self.db_error}"

    def _run_migrations(self):
        """Creates tables if absent and seeds the default values."""
        conn = self.db_pool.get_connection()
        cursor = conn.cursor()
        
        try:
            # 1. Create parking_lots table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS parking_lots (
                    id VARCHAR(50) PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    location TEXT,
                    total_slots INT NOT NULL
                ) ENGINE=InnoDB
            """)
            
            # 2. Create parking_slots table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS parking_slots (
                    id VARCHAR(50) PRIMARY KEY,
                    lot_id VARCHAR(50) NOT NULL,
                    label VARCHAR(20) NOT NULL,
                    status VARCHAR(20) NOT NULL,
                    type VARCHAR(20) NOT NULL,
                    price_per_hour DECIMAL(10,2) NOT NULL,
                    sensor_id VARCHAR(50) UNIQUE,
                    FOREIGN KEY (lot_id) REFERENCES parking_lots(id) ON DELETE CASCADE
                ) ENGINE=InnoDB
            """)
            
            # 3. Create bookings table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS bookings (
                    id VARCHAR(50) PRIMARY KEY,
                    slot_id VARCHAR(50) NOT NULL,
                    slot_label VARCHAR(20) NOT NULL,
                    lot_name VARCHAR(100) NOT NULL,
                    vehicle_number VARCHAR(20) NOT NULL,
                    start_time VARCHAR(30) NOT NULL,
                    duration_hours INT NOT NULL,
                    total_price DECIMAL(10,2) NOT NULL,
                    status VARCHAR(20) NOT NULL,
                    payment_status VARCHAR(20) NOT NULL,
                    booking_reference VARCHAR(20) UNIQUE NOT NULL,
                    created_at VARCHAR(30) NOT NULL,
                    FOREIGN KEY (slot_id) REFERENCES parking_slots(id) ON DELETE CASCADE
                ) ENGINE=InnoDB
            """)
            
            # 4. Create system_logs table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS system_logs (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    timestamp VARCHAR(30) NOT NULL,
                    module VARCHAR(50) NOT NULL,
                    message TEXT NOT NULL,
                    type VARCHAR(20) NOT NULL
                ) ENGINE=InnoDB
            """)
            
            # Commit structural migrations
            conn.commit()
            
            # 5. Seed initial rows if empty
            cursor.execute("SELECT COUNT(*) FROM parking_lots")
            if cursor.fetchone()[0] == 0:
                # Seed Lots
                lots = [
                    ("lot-a", "Downtown Plaza (Lot A)", "Downtown Core, Sector 4", 12),
                    ("lot-b", "Metro Transit Hub (Lot B)", "Railway Station East Gate", 12),
                    ("lot-c", "Beachfront Boulevard (Lot C)", "Coastal Drive, Beach Area", 12)
                ]
                cursor.executemany("INSERT INTO parking_lots (id, name, location, total_slots) VALUES (%s, %s, %s, %s)", lots)
                
                # Seed Slots Lot A
                slot_types_a = [
                    ("compact", 5.0), ("compact", 5.0), ("compact", 5.0), ("compact", 5.0),
                    ("suv", 8.0), ("suv", 8.0), ("suv", 8.0), ("suv", 8.0),
                    ("ev", 10.0), ("ev", 10.0), ("compact", 5.0), ("compact", 5.0)
                ]
                slots_a = []
                for idx, (stype, price) in enumerate(slot_types_a):
                    slots_a.append((
                        f"lot-a-slot-{idx + 1}", "lot-a", f"A-{idx + 1:02d}", "available", stype, price, f"sns-a-{idx + 1:02d}"
                    ))
                cursor.executemany("INSERT INTO parking_slots (id, lot_id, label, status, type, price_per_hour, sensor_id) VALUES (%s, %s, %s, %s, %s, %s, %s)", slots_a)

                # Seed Slots Lot B
                slot_types_b = [
                    ("compact", 4.0), ("compact", 4.0), ("compact", 4.0), ("compact", 4.0),
                    ("suv", 7.0), ("suv", 7.0), ("suv", 7.0), ("suv", 7.0),
                    ("ev", 9.0), ("ev", 9.0), ("compact", 4.0), ("compact", 4.0)
                ]
                slots_b = []
                for idx, (stype, price) in enumerate(slot_types_b):
                    slots_b.append((
                        f"lot-b-slot-{idx + 1}", "lot-b", f"B-{idx + 1:02d}", "available", stype, price, f"sns-b-{idx + 1:02d}"
                    ))
                cursor.executemany("INSERT INTO parking_slots (id, lot_id, label, status, type, price_per_hour, sensor_id) VALUES (%s, %s, %s, %s, %s, %s, %s)", slots_b)

                # Seed Slots Lot C
                slot_types_c = [
                    ("compact", 6.0), ("compact", 6.0), ("compact", 6.0), ("compact", 6.0),
                    ("suv", 10.0), ("suv", 10.0), ("suv", 10.0), ("suv", 10.0),
                    ("ev", 12.0), ("ev", 12.0), ("compact", 6.0), ("compact", 6.0)
                ]
                slots_c = []
                for idx, (stype, price) in enumerate(slot_types_c):
                    slots_c.append((
                        f"lot-c-slot-{idx + 1}", "lot-c", f"C-{idx + 1:02d}", "available", stype, price, f"sns-c-{idx + 1:02d}"
                    ))
                cursor.executemany("INSERT INTO parking_slots (id, lot_id, label, status, type, price_per_hour, sensor_id) VALUES (%s, %s, %s, %s, %s, %s, %s)", slots_c)
                
                conn.commit()
                self.add_log("Migrations", "Database tables seeded with default lot and slot structures.", "info")
                
        except Exception as e:
            conn.rollback()
            self.add_log("Migrations", f"Migration seeding failed: {str(e)}", "error")
            raise e
        finally:
            cursor.close()
            conn.close()

    def _seed_in_memory_data(self):
        """Initializes fallback dataset if MySQL is offline."""
        lot_a_id = "lot-a"
        self.lots[lot_a_id] = {"id": lot_a_id, "name": "Downtown Plaza (Lot A)", "location": "Downtown Core, Sector 4", "total_slots": 12}
        lot_b_id = "lot-b"
        self.lots[lot_b_id] = {"id": lot_b_id, "name": "Metro Transit Hub (Lot B)", "location": "Railway Station East Gate", "total_slots": 12}
        lot_c_id = "lot-c"
        self.lots[lot_c_id] = {"id": lot_c_id, "name": "Beachfront Boulevard (Lot C)", "location": "Coastal Drive, Beach Area", "total_slots": 12}

        # Lot A
        slot_types_a = [("compact", 5.0), ("compact", 5.0), ("compact", 5.0), ("compact", 5.0), ("suv", 8.0), ("suv", 8.0), ("suv", 8.0), ("suv", 8.0), ("ev", 10.0), ("ev", 10.0), ("compact", 5.0), ("compact", 5.0)]
        for idx, (stype, price) in enumerate(slot_types_a):
            sid = f"{lot_a_id}-slot-{idx + 1}"
            self.slots[sid] = {"id": sid, "lot_id": lot_a_id, "label": f"A-{idx + 1:02d}", "status": "available", "type": stype, "price_per_hour": price, "sensor_id": f"sns-a-{idx + 1:02d}"}
            self.slot_locks[sid] = threading.Lock()

        # Lot B
        slot_types_b = [("compact", 4.0), ("compact", 4.0), ("compact", 4.0), ("compact", 4.0), ("suv", 7.0), ("suv", 7.0), ("suv", 7.0), ("suv", 7.0), ("ev", 9.0), ("ev", 9.0), ("compact", 4.0), ("compact", 4.0)]
        for idx, (stype, price) in enumerate(slot_types_b):
            sid = f"{lot_b_id}-slot-{idx + 1}"
            self.slots[sid] = {"id": sid, "lot_id": lot_b_id, "label": f"B-{idx + 1:02d}", "status": "available", "type": stype, "price_per_hour": price, "sensor_id": f"sns-b-{idx + 1:02d}"}
            self.slot_locks[sid] = threading.Lock()

        # Lot C
        slot_types_c = [("compact", 6.0), ("compact", 6.0), ("compact", 6.0), ("compact", 6.0), ("suv", 10.0), ("suv", 10.0), ("suv", 10.0), ("suv", 10.0), ("ev", 12.0), ("ev", 12.0), ("compact", 6.0), ("compact", 6.0)]
        for idx, (stype, price) in enumerate(slot_types_c):
            sid = f"{lot_c_id}-slot-{idx + 1}"
            self.slots[sid] = {"id": sid, "lot_id": lot_c_id, "label": f"C-{idx + 1:02d}", "status": "available", "type": stype, "price_per_hour": price, "sensor_id": f"sns-c-{idx + 1:02d}"}
            self.slot_locks[sid] = threading.Lock()

        self.add_log("System", "In-Memory database structures initialized for fallback.", "info")

    def add_log(self, module, message, log_type="info"):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = {
            "timestamp": timestamp,
            "module": module,
            "message": message,
            "type": log_type
        }
        
        # Dual logs write: keep locally for fast tickers
        with self.lock:
            self.logs.append(log_entry)
            if len(self.logs) > 100:
                self.logs.pop(0)
                
        # Write to MySQL if connected
        if self.use_mysql:
            try:
                conn = self.db_pool.get_connection()
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO system_logs (timestamp, module, message, type) VALUES (%s, %s, %s, %s)",
                    (timestamp, module, message, log_type)
                )
                conn.commit()
                cursor.close()
                conn.close()
            except Exception:
                pass # Suppress writing errors to prevent recursion crashes

    def get_lots(self):
        if not self.use_mysql:
            with self.lock:
                return list(self.lots.values())
                
        conn = self.db_pool.get_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT id, name, location, total_slots FROM parking_lots")
            return cursor.fetchall()
        finally:
            cursor.close()
            conn.close()

    def get_slots(self, lot_id=None):
        if not self.use_mysql:
            with self.lock:
                if lot_id:
                    return [s for s in self.slots.values() if s["lot_id"] == lot_id]
                return list(self.slots.values())
                
        conn = self.db_pool.get_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            if lot_id:
                cursor.execute("SELECT id, lot_id, label, status, type, price_per_hour, sensor_id FROM parking_slots WHERE lot_id = %s", (lot_id,))
            else:
                cursor.execute("SELECT id, lot_id, label, status, type, price_per_hour, sensor_id FROM parking_slots")
            
            rows = cursor.fetchall()
            for r in rows:
                r["price_per_hour"] = float(r["price_per_hour"])
            return rows
        finally:
            cursor.close()
            conn.close()

    def get_slot(self, slot_id):
        if not self.use_mysql:
            with self.lock:
                return self.slots.get(slot_id)
                
        conn = self.db_pool.get_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT id, lot_id, label, status, type, price_per_hour, sensor_id FROM parking_slots WHERE id = %s", (slot_id,))
            row = cursor.fetchone()
            if row:
                row["price_per_hour"] = float(row["price_per_hour"])
            return row
        finally:
            cursor.close()
            conn.close()

    def get_bookings(self):
        if not self.use_mysql:
            with self.lock:
                return list(self.bookings.values())
                
        conn = self.db_pool.get_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT id, slot_id, slot_label, lot_name, vehicle_number, start_time, duration_hours, total_price, status, payment_status, booking_reference, created_at FROM bookings")
            rows = cursor.fetchall()
            for r in rows:
                r["total_price"] = float(r["total_price"])
            return rows
        finally:
            cursor.close()
            conn.close()

    def get_logs(self):
        # Quick fallback reading local list
        if not self.use_mysql:
            with self.lock:
                return list(reversed(self.logs))
                
        conn = self.db_pool.get_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT timestamp, module, message, type FROM system_logs ORDER BY id DESC LIMIT 100")
            return cursor.fetchall()
        except Exception:
            with self.lock:
                return list(reversed(self.logs))
        finally:
            cursor.close()
            conn.close()

    def update_sensor_state(self, slot_id, is_occupied):
        if not self.use_mysql:
            # In-memory implementation (uses fallback dicts)
            with self.lock:
                slot = self.slots.get(slot_id)
                if not slot: return False, "Slot not found"
                sensor_id = slot["sensor_id"]
                old_status = slot["status"]
                new_status = "occupied" if is_occupied else "available"
                
                if is_occupied:
                    if old_status == "reserved":
                        slot["status"] = "occupied"
                        booking = next((b for b in self.bookings.values() if b["slot_id"] == slot_id and b["status"] == "confirmed"), None)
                        if booking:
                            booking["status"] = "checked_in"
                            self.add_log("IoT Sensor Ingestion", f"IoT Sensor {sensor_id} detected car. Slot {slot['label']} booking checked-in automatically.", "success")
                    elif old_status == "occupied":
                        pass
                    else:
                        slot["status"] = "occupied"
                        self.add_log("IoT Sensor Ingestion", f"Alert: Unauthorized vehicle occupancy detected at Slot {slot['label']} (IoT sensor {sensor_id} triggered).", "warning")
                else:
                    if old_status == "occupied":
                        booking = next((b for b in self.bookings.values() if b["slot_id"] == slot_id and b["status"] in ["checked_in", "confirmed"]), None)
                        if booking:
                            booking["status"] = "completed"
                            slot["status"] = "available"
                            self.add_log("IoT Sensor Ingestion", f"IoT Sensor {sensor_id} vacant. Booking {booking['booking_reference']} completed. Slot {slot['label']} released.", "success")
                        else:
                            slot["status"] = "available"
                            self.add_log("IoT Sensor Ingestion", f"IoT Sensor {sensor_id} vacant. Slot {slot['label']} is now available.", "info")
                    elif old_status == "reserved":
                        pass
                    else:
                        slot["status"] = "available"
                return True, f"Slot {slot['label']} status updated"

        # MySQL transaction with FOR UPDATE locks
        conn = self.db_pool.get_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            # Read and lock slot
            cursor.execute("SELECT label, status, sensor_id FROM parking_slots WHERE id = %s FOR UPDATE", (slot_id,))
            slot = cursor.fetchone()
            if not slot:
                return False, "Slot not found"
                
            label = slot["label"]
            old_status = slot["status"]
            sensor_id = slot["sensor_id"]
            
            if is_occupied:
                if old_status == "reserved":
                    cursor.execute("UPDATE parking_slots SET status = 'occupied' WHERE id = %s", (slot_id,))
                    # Fetch active booking
                    cursor.execute("SELECT id FROM bookings WHERE slot_id = %s AND status = 'confirmed'", (slot_id,))
                    booking = cursor.fetchone()
                    if booking:
                        cursor.execute("UPDATE bookings SET status = 'checked_in' WHERE id = %s", (booking["id"],))
                        self.add_log("IoT Sensor Ingestion", f"IoT Sensor {sensor_id} detected car. Slot {label} booking checked-in automatically.", "success")
                    else:
                        self.add_log("IoT Sensor Ingestion", f"IoT Sensor {sensor_id} occupied. No matching booking details found.", "warning")
                elif old_status == "occupied":
                    pass
                else:
                    cursor.execute("UPDATE parking_slots SET status = 'occupied' WHERE id = %s", (slot_id,))
                    self.add_log("IoT Sensor Ingestion", f"Alert: Unauthorized vehicle occupancy detected at Slot {label} (IoT sensor {sensor_id} triggered).", "warning")
            else:
                if old_status == "occupied":
                    cursor.execute("SELECT id, booking_reference FROM bookings WHERE slot_id = %s AND status IN ('checked_in', 'confirmed')", (slot_id,))
                    booking = cursor.fetchone()
                    if booking:
                        cursor.execute("UPDATE bookings SET status = 'completed' WHERE id = %s", (booking["id"],))
                        cursor.execute("UPDATE parking_slots SET status = 'available' WHERE id = %s", (slot_id,))
                        self.add_log("IoT Sensor Ingestion", f"IoT Sensor {sensor_id} vacant. Booking {booking['booking_reference']} completed. Slot {label} released.", "success")
                    else:
                        cursor.execute("UPDATE parking_slots SET status = 'available' WHERE id = %s", (slot_id,))
                        self.add_log("IoT Sensor Ingestion", f"IoT Sensor {sensor_id} vacant. Slot {label} is now available.", "info")
                elif old_status == "reserved":
                    pass
                else:
                    cursor.execute("UPDATE parking_slots SET status = 'available' WHERE id = %s", (slot_id,))
            
            conn.commit()
            return True, f"Slot {label} status updated successfully."
            
        except Exception as e:
            conn.rollback()
            return False, f"Sensor state commit failed: {str(e)}"
        finally:
            cursor.close()
            conn.close()

    def create_booking(self, slot_id, vehicle_number, duration_hours, simulate_concurrency=False, transaction_id=None):
        tx_label = f" [Tx: {transaction_id}]" if transaction_id else ""
        
        # 1. Fallback to in-memory locks if MySQL is offline
        if not self.use_mysql:
            if slot_id not in self.slot_locks:
                return False, "Invalid slot reference", None
            slot_lock = self.slot_locks[slot_id]
            self.add_log("Lock Manager (Fallback)", f"Attempting to acquire slot lock for {slot_id}{tx_label}...", "info")
            
            acquired = slot_lock.acquire(blocking=True, timeout=3.0)
            if not acquired:
                self.add_log("Lock Manager (Fallback)", f"Failed to acquire lock for {slot_id}{tx_label} - Operation timed out.", "error")
                return False, "Booking lock timeout: Someone else is currently reserving this slot.", None
                
            try:
                self.add_log("Lock Manager (Fallback)", f"Lock acquired for slot {slot_id}{tx_label}. Processing allocation.", "success")
                with self.lock:
                    slot = self.slots.get(slot_id)
                    if not slot or slot["status"] != "available":
                        return False, "Slot is no longer available.", None
                
                if simulate_concurrency:
                    self.add_log("Allocation Engine", f"Simulating reservation delay (1.5s) for {slot['label']}{tx_label}...", "warning")
                    time.sleep(1.5)
                
                booking_ref = f"PK-{uuid.uuid4().hex[:8].upper()}"
                total_price = 100.0 + (duration_hours - 1) * 50.0
                
                booking = {
                    "id": str(uuid.uuid4()), "slot_id": slot_id, "slot_label": slot["label"],
                    "lot_name": self.lots[slot["lot_id"]]["name"], "vehicle_number": vehicle_number,
                    "start_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "duration_hours": duration_hours,
                    "total_price": total_price, "status": "confirmed", "payment_status": "paid",
                    "booking_reference": booking_ref, "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
                
                with self.lock:
                    slot["status"] = "reserved"
                    self.bookings[booking["id"]] = booking
                    
                self.add_log("Allocation Engine", f"Successfully reserved Slot {slot['label']} for {vehicle_number}. Reference: {booking_ref}.", "success")
                return True, "Booking confirmed!", booking
            finally:
                slot_lock.release()
                self.add_log("Lock Manager (Fallback)", f"Released lock for slot {slot_id}{tx_label}.", "info")

        # MySQL transaction locking with Pessimistic Locking FOR UPDATE
        self.add_log("Lock Manager (MySQL)", f"Opening transaction connection to MySQL for {slot_id}{tx_label}...", "info")
        conn = self.db_pool.get_connection()
        cursor = conn.cursor(dictionary=True)
        
        try:
            self.add_log("Lock Manager (MySQL)", f"Acquiring row-level lock (SELECT FOR UPDATE) on slot {slot_id}{tx_label}...", "info")
            # Query and acquire lock
            cursor.execute("SELECT label, status, type, price_per_hour, lot_id FROM parking_slots WHERE id = %s FOR UPDATE", (slot_id,))
            slot = cursor.fetchone()
            
            if not slot:
                conn.rollback()
                self.add_log("Lock Manager (MySQL)", f"Aborted{tx_label}: slot not found.", "error")
                return False, "Slot not found.", None
                
            label = slot["label"]
            status = slot["status"]
            price_per_hour = float(slot["price_per_hour"])
            lot_id = slot["lot_id"]
            
            if status != "available":
                conn.rollback()
                self.add_log("Lock Manager (MySQL)", f"Collision abort{tx_label}: slot {label} has status '{status}'.", "error")
                return False, f"Slot {label} is no longer available (Current status: {status}).", None
                
            self.add_log("Lock Manager (MySQL)", f"Lock GRANTED for Slot {label}{tx_label}.", "success")
            
            # Simulate latency to demonstrate concurrency locks
            if simulate_concurrency:
                self.add_log("Allocation Engine", f"Simulating reservation delay (1.5s) for Slot {label}{tx_label}...", "warning")
                time.sleep(1.5)
                
            # Fetch Lot details
            cursor.execute("SELECT name FROM parking_lots WHERE id = %s", (lot_id,))
            lot = cursor.fetchone()
            lot_name = lot["name"] if lot else "Unknown Location"
            
            # Write reservation
            booking_id = str(uuid.uuid4())
            booking_ref = f"PK-{uuid.uuid4().hex[:8].upper()}"
            total_price = 100.0 + (duration_hours - 1) * 50.0
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            cursor.execute("""
                INSERT INTO bookings (id, slot_id, slot_label, lot_name, vehicle_number, start_time, duration_hours, total_price, status, payment_status, booking_reference, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (booking_id, slot_id, label, lot_name, vehicle_number, now_str, duration_hours, total_price, "confirmed", "paid", booking_ref, now_str))
            
            # Update Slot status to reserved
            cursor.execute("UPDATE parking_slots SET status = 'reserved' WHERE id = %s", (slot_id,))
            
            # Commit transaction!
            conn.commit()
            self.add_log("Allocation Engine", f"Successfully reserved Slot {label} for {vehicle_number}. Reference: {booking_ref}. Price: ₹{total_price:.2f}", "success")
            
            booking = {
                "id": booking_id, "slot_id": slot_id, "slot_label": label, "lot_name": lot_name,
                "vehicle_number": vehicle_number, "start_time": now_str, "duration_hours": duration_hours,
                "total_price": total_price, "status": "confirmed", "payment_status": "paid",
                "booking_reference": booking_ref, "created_at": now_str
            }
            return True, "Booking confirmed!", booking
            
        except Exception as e:
            conn.rollback()
            self.add_log("Lock Manager (MySQL)", f"Transaction failure{tx_label}: {str(e)}", "error")
            return False, f"MySQL Transaction error: {str(e)}", None
        finally:
            cursor.close()
            conn.close()

    def reset_system(self):
        if not self.use_mysql:
            # Fallback reset
            with self.lock:
                self.lots.clear()
                self.slots.clear()
                self.slot_locks.clear()
                self.bookings.clear()
                self.logs.clear()
                self._seed_in_memory_data()
                self.add_log("System Reset", "All local fallbacks reset to defaults.", "info")
                return True
                
        conn = self.db_pool.get_connection()
        cursor = conn.cursor()
        try:
            # Truncate tables with integrity disabled temporarily
            cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
            cursor.execute("TRUNCATE TABLE bookings")
            cursor.execute("TRUNCATE TABLE parking_slots")
            cursor.execute("TRUNCATE TABLE parking_lots")
            cursor.execute("TRUNCATE TABLE system_logs")
            cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
            conn.commit()
            
            # Rerun migrations to seed
            self._run_migrations()
            
            # Flush log local caches
            with self.lock:
                self.logs.clear()
                
            self.add_log("System Reset", "All MySQL database tables truncated and re-seeded.", "info")
            return True
        except Exception as e:
            conn.rollback()
            self.add_log("System Reset", f"Database purge failed: {str(e)}", "error")
            return False
        finally:
            cursor.close()
            conn.close()

    def add_slot(self, lot_id, label, slot_type, price_per_hour, sensor_id):
        """
        Dynamically adds a new parking slot into the system database or in-memory fallback.
        Enforces unique label per lot and globally unique sensor_id.
        """
        if not lot_id or not label or not slot_type or not sensor_id:
            return False, "All fields (Lot ID, Slot Label, Type, Sensor ID) are required."

        # In-memory implementation (uses fallback dicts)
        if not self.use_mysql:
            with self.lock:
                for s in self.slots.values():
                    if s["lot_id"] == lot_id and s["label"].lower() == label.lower():
                        return False, f"Slot label {label} already exists in this lot."
                    if s["sensor_id"].lower() == sensor_id.lower():
                        return False, f"Sensor ID {sensor_id} is already assigned to another slot."
                
                # Check that lot exists
                if lot_id not in self.lots:
                    return False, f"Lot ID {lot_id} does not exist."
                
                slot_id = f"{lot_id}-slot-{uuid.uuid4().hex[:6]}"
                self.slots[slot_id] = {
                    "id": slot_id,
                    "lot_id": lot_id,
                    "label": label,
                    "status": "available",
                    "type": slot_type,
                    "price_per_hour": float(price_per_hour),
                    "sensor_id": sensor_id
                }
                self.slot_locks[slot_id] = threading.Lock()
                self.lots[lot_id]["total_slots"] += 1
                
            self.add_log("Slot Manager", f"Dynamically added Slot {label} to lot {lot_id} (Sensor: {sensor_id}).", "success")
            return True, f"Slot {label} added successfully."

        # MySQL transaction
        conn = self.db_pool.get_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            # Check duplicate label
            cursor.execute("SELECT id FROM parking_slots WHERE lot_id = %s AND LOWER(label) = %s", (lot_id, label.lower()))
            if cursor.fetchone():
                return False, f"Slot label {label} already exists in this lot."
                
            # Check duplicate sensor
            cursor.execute("SELECT id FROM parking_slots WHERE LOWER(sensor_id) = %s", (sensor_id.lower(),))
            if cursor.fetchone():
                return False, f"Sensor ID {sensor_id} is already assigned to another slot."
                
            # Verify lot exists
            cursor.execute("SELECT id FROM parking_lots WHERE id = %s", (lot_id,))
            if not cursor.fetchone():
                return False, f"Lot ID {lot_id} does not exist."

            slot_id = f"{lot_id}-slot-{uuid.uuid4().hex[:6]}"
            cursor.execute("""
                INSERT INTO parking_slots (id, lot_id, label, status, type, price_per_hour, sensor_id)
                VALUES (%s, %s, %s, 'available', %s, %s, %s)
            """, (slot_id, lot_id, label, slot_type, float(price_per_hour), sensor_id))
            
            # Increment slot count in lots
            cursor.execute("UPDATE parking_lots SET total_slots = total_slots + 1 WHERE id = %s", (lot_id,))
            
            conn.commit()
            self.add_log("Slot Manager", f"Dynamically added Slot {label} to lot {lot_id} (Sensor: {sensor_id}).", "success")
            return True, f"Slot {label} added successfully."
            
        except Exception as e:
            conn.rollback()
            self.add_log("Slot Manager", f"Database error adding slot {label}: {str(e)}", "error")
            return False, f"Database error: {str(e)}"
        finally:
            cursor.close()
            conn.close()
