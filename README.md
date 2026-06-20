# ParkSmart — IoT-Enabled Smart Parking Management System

A full-stack web application that designs, implements and demonstrates a
real-time parking slot **discovery → allocation → reservation → IoT
verification** pipeline, built as a submission for the *System Design — Case
Study: Designing a Parking Slot Booking System* (ITM Skills University, B.Tech
CSE, Sem IV).

---

## Project Overview

ParkSmart digitises an entire parking operation behind a single Flask REST API
and a real-time operator dashboard:

- **Operations Dashboard** — live counts of available / reserved / occupied
  slots, revenue, and active reservations.
- **Interactive Slot Map** — per-lot grid of every bay, colour-coded by live
  status. Operators can reserve a specific bay manually or hand the decision
  to the allocation engine.
- **Smart Allocation Engine** — given a vehicle number, type, and duration the
  engine filters, ranks, and reserves the single best-fit bay automatically,
  exposing a step-by-step reasoning trace.
- **Concurrency-safe transactions** — every reservation runs inside a
  pessimistic row-lock (`SELECT … FOR UPDATE`) so two simultaneous attempts
  on the same bay can never both succeed. Demonstrated live by the built-in
  *Concurrency Race-Condition Inspector*.
- **IoT Sensor Simulation** — each bay carries a unique `sensor_id`; toggling
  its state drives realistic booking-lifecycle transitions (auto check-in,
  auto check-out, unauthorised-occupancy alerts).
- **Resilient dual-mode persistence** — attempts a MySQL connection on
  startup, transparently falls back to a thread-safe in-memory store if the
  DB is unreachable, so the app is always demonstrable.

The architecture is documented in detail in
[`SystemArchitectureDiagram.png`](./SystemArchitectureDiagram.png) and
[`ParkSmart_Project_Documentation.pdf`](./ParkSmart_Project_Documentation.pdf).

---

## Setup Instructions

Tested on macOS / Linux with Python 3.10+ (also runs on 3.14).

```bash
# 1. clone the repo and enter the project
git clone <REPO_URL>
cd systeml

# 2. (recommended) create a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 3. install Python dependencies
pip install -r requirements.txt
```

### MySQL (optional)

The app runs out-of-the-box without MySQL — it auto-fallbacks to an in-memory
store. To use MySQL instead, create an empty database and supply credentials
through the dashboard:

```sql
CREATE DATABASE parksmart CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

Then in the dashboard, open the database modal (top-right) and submit host /
port / user / password / database. Schema migration and seeding happen
automatically on first connection.

---

## Dependencies

Runtime (see `requirements.txt`):

| Package                  | Purpose                                                |
| ------------------------ | ------------------------------------------------------ |
| `flask`                  | HTTP server + routing for the REST API                 |
| `flask-cors`             | CORS headers on the JSON endpoints                     |
| `mysql-connector-python` | Pooled MySQL connections + `SELECT … FOR UPDATE` locks |

---

## Execution Steps

### 1. Run the application

```bash
python3 app.py
```

The Flask dev server binds to `http://127.0.0.1:5000`. Open that URL in a
browser to use the dashboard. The system seeds three demo lots (Downtown
Plaza – Lot A, Metro Transit Hub – Lot B, Beachfront Boulevard – Lot C), 12
slots each, mixed compact / SUV / EV-charging bays.

### 2. Try the core flows

- **Manual booking** — go to *Interactive Slot Map*, pick a lot, click any
  green slot, fill the form, *Process Secure Reservation*.
- **Smart allocation** — from the same panel click *Use Smart Allocation*,
  enter a vehicle plate + type + duration, *Run Optimization Algorithm*.
- **Concurrency test** — click any *available* slot, then *Run Concurrency
  Double-Booking Test*. The inspector shows TX-ALPHA committing while
  TX-BETA is blocked and rolled back.
- **IoT simulation** — *IoT Sensor Simulator* tab → toggle a *Vacant / Car
  Present* switch and watch the booking lifecycle transition in real time.

---

## Project Structure

```
systeml/
├── app.py                                  # Flask app, REST routes
├── allocation.py                           # Smart allocation engine
├── database.py                             # Dual-mode persistence layer
├── templates/index.html                    # Single-page dashboard
├── static/css/style.css                    # Glassmorphism dark theme
├── static/js/app.js                        # Front-end controller (vanilla JS)
├── requirements.txt                        # Python dependencies
├── SystemArchitectureDiagram.png           # Mandatory deliverable #1
├── ParkSmart_Project_Documentation.pdf     # Mandatory deliverable #4
└── README.md                               # this file (Mandatory deliverable #3)
```

---

## Additional Project Details

### REST API surface (12 endpoints)

| Endpoint                    | Method | Purpose                                          |
| --------------------------- | :----: | ------------------------------------------------ |
| `/api/lots`                 |  GET   | List all parking lots                            |
| `/api/slots`                |  GET   | List slots, optional `?lot_id=` filter           |
| `/api/bookings`             |  GET   | List all bookings                                |
| `/api/logs`                 |  GET   | System audit log feed                            |
| `/api/dashboard/stats`      |  GET   | Aggregate occupancy / revenue metrics            |
| `/api/bookings/create`      |  POST  | Manual or auto-allocated reservation             |
| `/api/algorithm/simulate`   |  POST  | Run the allocation engine in sandbox mode        |
| `/api/concurrency/test`     |  POST  | Spawn two parallel TXs against the same slot     |
| `/api/slots/sensor`         |  POST  | Push a simulated IoT occupancy event             |
| `/api/slots/add`            |  POST  | Provision a new slot at runtime                  |
| `/api/system/db-status`     |  GET   | Inspect current MySQL/fallback state             |
| `/api/system/db-config`     |  POST  | (Re)connect to a MySQL instance                  |

### Allocation algorithm (in plain English)

1. Validate vehicle number & duration (1 – 24 hours).
2. Fetch all slots for the target lot.
3. Filter by vehicle-type compatibility (EV → EV only; SUV → SUV only;
   Compact → compact preferred, SUV as fallback).
4. Keep only slots with `status == "available"`.
5. Sort survivors by (preference-score, slot-index) so exact-type matches
   nearer the entrance win.
6. Pick the top-ranked slot.
7. Open a row-level lock, re-check status, write the booking, mark slot
   *reserved*, commit. On lock contention or status change, roll back.

### Database schema

| Table           | Key columns                                                                                 |
| --------------- | ------------------------------------------------------------------------------------------- |
| `parking_lots`  | `id (PK)`, `name`, `location`, `total_slots`                                                |
| `parking_slots` | `id (PK)`, `lot_id (FK)`, `label`, `status`, `type`, `price_per_hour`, `sensor_id (UNIQUE)` |
| `bookings`      | `id (PK)`, `slot_id (FK)`, `vehicle_number`, `status`, `total_price`, `booking_reference`   |
| `system_logs`   | `id (PK, AUTO_INCREMENT)`, `timestamp`, `module`, `message`, `type`                         |

### Tech stack

- **Backend** — Python 3, Flask, Flask-CORS
- **Database** — MySQL 8 (pooled, `SELECT … FOR UPDATE`) **or** in-memory
  dict + `threading.Lock` fallback (auto)
- **Frontend** — HTML5 / CSS3 (glassmorphism dark theme) / vanilla JS, no
  build step, no framework
- **Architecture style** — Layered REST: Presentation → API → Business Logic
  → Data / Device

---

## Submission

- **GitHub repo:** _(replace with your repository URL once pushed)_
- **Consolidated PDF:** [`ParkSmart_Project_Documentation.pdf`](./ParkSmart_Project_Documentation.pdf)
- **Architecture diagram:** [`SystemArchitectureDiagram.png`](./SystemArchitectureDiagram.png)
- **Source code:** `app.py`, `allocation.py`, `database.py`, plus `templates/`
  and `static/`

— Prity Prajapati · B.Tech CSE · ITM Skills University · Semester IV
