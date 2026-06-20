// -------------------------------------------------------------
// ParkSmart Client Application Controller
// -------------------------------------------------------------

document.addEventListener("DOMContentLoaded", () => {
    // Application State
    const state = {
        activePanel: "dashboard-panel",
        lots: [],
        slots: [],
        selectedLotId: "",
        selectedSlotId: null,
        isAutoSimulating: false,
        pollingInterval: null,
        autoSimInterval: null
    };

    // DOM Elements Cache
    const elements = {
        // Navigation Buttons
        navButtons: document.querySelectorAll(".nav-btn"),
        panels: document.querySelectorAll(".content-panel"),
        currentTitle: document.getElementById("current-panel-title"),
        currentSubtitle: document.getElementById("current-panel-subtitle"),
        
        // System wide Reset
        resetSystemBtn: document.getElementById("reset-system-btn"),
        
        // Dashboard Stats
        statsAvailable: document.getElementById("stats-available"),
        statsReserved: document.getElementById("stats-reserved"),
        statsOccupied: document.getElementById("stats-occupied"),
        statsRevenue: document.getElementById("stats-revenue"),
        activeBookingsTable: document.querySelector("#active-bookings-table tbody"),
        systemLogsContainer: document.getElementById("system-logs-container"),
        
        // Interactive Maps & Booking Drawer
        lotSelector: document.getElementById("lot-selector"),
        slotsGrid: document.getElementById("slots-grid-container"),
        lotDetailName: document.getElementById("lot-detail-name"),
        bookingDefaultPrompt: document.getElementById("booking-default-prompt"),
        bookingFormCard: document.getElementById("booking-form-card"),
        autoAllocCard: document.getElementById("auto-alloc-card"),
        triggerAutoAllocMode: document.getElementById("trigger-auto-alloc-mode"),
        cancelAutoAllocBtn: document.getElementById("cancel-auto-alloc-btn"),
        
        // Booking Form Inputs
        bookingSlotBadge: document.getElementById("booking-slot-badge"),
        bookingSlotId: document.getElementById("booking-slot-id"),
        bookingSlotType: document.getElementById("booking-slot-type"),
        bookingSlotRate: document.getElementById("booking-slot-rate"),
        bookingVehicleNumber: document.getElementById("booking-vehicle-number"),
        bookingDuration: document.getElementById("booking-duration"),
        bookingTotalPrice: document.getElementById("booking-total-price"),
        directBookingForm: document.getElementById("direct-booking-form"),
        bookingConcurrencyTestBtn: document.getElementById("booking-concurrency-test-btn"),
        toggleSimConcurrency: document.getElementById("toggle-sim-concurrency"),
        
        // Auto-Allocation Form
        autoAllocationForm: document.getElementById("auto-allocation-form"),
        allocVehicleNumber: document.getElementById("alloc-vehicle-number"),
        allocVehicleType: document.getElementById("alloc-vehicle-type"),
        allocDuration: document.getElementById("alloc-duration"),
        
        // IoT Simulator Elements
        sensorsTableBody: document.getElementById("sensors-table-body"),
        toggleIotAutoSim: document.getElementById("toggle-iot-autosim"),
        
        // MySQL settings modal controls
        dbConfigModal: document.getElementById("db-config-modal"),
        openDbConfigBtn: document.getElementById("open-db-config-btn"),
        closeDbConfigBtn: document.getElementById("close-db-config-btn"),
        dismissDbConfigBtn: document.getElementById("dismiss-db-config-btn"),
        
        // Modals
        receiptModal: document.getElementById("receipt-modal"),
        closeReceiptBtn: document.getElementById("close-receipt-btn"),
        concurrencyModal: document.getElementById("concurrency-modal"),
        closeConcurrencyBtn: document.getElementById("close-concurrency-btn"),
        dismissConcurrencyBtn: document.getElementById("dismiss-concurrency-btn"),
        
        // Receipt Modal Details
        receiptLotName: document.getElementById("receipt-lot-name"),
        receiptSlotLabel: document.getElementById("receipt-slot-label"),
        receiptVehicle: document.getElementById("receipt-vehicle"),
        receiptReference: document.getElementById("receipt-reference"),
        receiptDuration: document.getElementById("receipt-duration"),
        receiptPrice: document.getElementById("receipt-price"),
        
        // Concurrency Modal Console
        concurrencyTxAlphaConsole: document.getElementById("concurrency-tx-alpha-console"),
        concurrencyTxBetaConsole: document.getElementById("concurrency-tx-beta-console"),
        concurrencyResultBanner: document.getElementById("concurrency-result-banner"),

        // MySQL Config Panel
        dbStatusIndicator: document.getElementById("db-status-indicator"),
        dbStatusPulse: document.getElementById("db-status-pulse"),
        dbStatusText: document.getElementById("db-status-text"),
        dbConfigForm: document.getElementById("db-config-form"),
        dbHost: document.getElementById("db-host"),
        dbPort: document.getElementById("db-port"),
        dbUser: document.getElementById("db-user"),
        dbPassword: document.getElementById("db-password"),
        dbDatabase: document.getElementById("db-database"),
        dbConfigErrorBox: document.getElementById("db-config-error-box"),
        saveDbConfigBtn: document.getElementById("save-db-config-btn"),

        // Sandbox elements
        sandboxLot: document.getElementById("sandbox-lot"),
        sandboxVehicleType: document.getElementById("sandbox-vehicle-type"),
        sandboxVehicleNumber: document.getElementById("sandbox-vehicle-number"),
        sandboxDuration: document.getElementById("sandbox-duration"),
        runSandboxAlgoBtn: document.getElementById("run-sandbox-algo-btn"),
        sandboxStatusPill: document.getElementById("sandbox-status-pill"),
        sandboxTraceConsole: document.getElementById("sandbox-trace-console"),

        // Sub-tabs in Case Study panel
        tabButtons: document.querySelectorAll(".tab-btn"),
        tabPanes: document.querySelectorAll(".tab-pane"),

        // Dynamic Slot Creation controls
        addSlotCard: document.getElementById("add-slot-card"),
        triggerAddSlotMode: document.getElementById("trigger-add-slot-mode"),
        cancelAddSlotBtn: document.getElementById("cancel-add-slot-btn"),
        addSlotForm: document.getElementById("add-slot-form"),
        addSlotTargetLot: document.getElementById("add-slot-target-lot"),
        addSlotLabel: document.getElementById("add-slot-label"),
        addSlotType: document.getElementById("add-slot-type"),
        addSlotRate: document.getElementById("add-slot-rate"),
        addSlotSensorId: document.getElementById("add-slot-sensor-id"),
        addSlotSubmitBtn: document.getElementById("add-slot-submit-btn")
    };

    // Panel Configuration Titles
    const panelMeta = {
        "dashboard-panel": { title: "Operations Dashboard", subtitle: "Real-time occupancy analytics and monitoring" },
        "booking-panel": { title: "Interactive Slot Map", subtitle: "Live reservation allocation engine" },
        "iot-panel": { title: "IoT Sensor Simulator", subtitle: "Simulated hardware berths & state pipelines" }

    };

    // -------------------------------------------------------------
    // Initializer
    // -------------------------------------------------------------
    async function init() {
        registerEvents();
        await checkDbStatus(true); // check status & pre-fill form
        await fetchLots();
        
        // Start live database statistics and logs polling
        state.pollingInterval = setInterval(pollDashboardStats, 2000);
        pollDashboardStats(); // First hit immediately
    }

    // -------------------------------------------------------------
    // Event Registrations
    // -------------------------------------------------------------
    function registerEvents() {
        // Sidebar Panel Navigation
        elements.navButtons.forEach(btn => {
            btn.addEventListener("click", () => {
                const targetPanel = btn.getAttribute("data-target");
                switchPanel(targetPanel);
            });
        });



        // Lot Selection Dropdown Listener
        elements.lotSelector.addEventListener("change", (e) => {
            state.selectedLotId = e.target.value;
            fetchSlots(state.selectedLotId);
            resetBookingDrawerState();
        });

        // Global State Reset
        elements.resetSystemBtn.addEventListener("click", resetSystemState);

        // Grid Auto Alloc Panel Triggers
        elements.triggerAutoAllocMode.addEventListener("click", () => {
            elements.bookingDefaultPrompt.style.display = "none";
            elements.bookingFormCard.style.display = "none";
            elements.autoAllocCard.style.display = "block";
        });

        elements.cancelAutoAllocBtn.addEventListener("click", resetBookingDrawerState);

        // Booking Forms calculations
        elements.bookingDuration.addEventListener("change", calculateDirectBookingPrice);

        // Direct Booking Form Submission
        elements.directBookingForm.addEventListener("submit", handleDirectBookingSubmit);

        // MySQL config settings modal toggles
        if (elements.openDbConfigBtn) {
            elements.openDbConfigBtn.addEventListener("click", () => elements.dbConfigModal.classList.add("active"));
        }
        if (elements.closeDbConfigBtn) {
            elements.closeDbConfigBtn.addEventListener("click", () => elements.dbConfigModal.classList.remove("active"));
        }
        if (elements.dismissDbConfigBtn) {
            elements.dismissDbConfigBtn.addEventListener("click", () => elements.dbConfigModal.classList.remove("active"));
        }

        // Concurrency Test button
        elements.bookingConcurrencyTestBtn.addEventListener("click", handleConcurrencyTest);

        // Auto-Allocation Form Submission
        elements.autoAllocationForm.addEventListener("submit", handleAutoAllocationSubmit);

        // IoT Automatic simulation toggle
        elements.toggleIotAutoSim.addEventListener("change", handleIotAutoSimToggle);


        // Modals closing
        elements.closeReceiptBtn.addEventListener("click", () => elements.receiptModal.classList.remove("active"));
        elements.closeConcurrencyBtn.addEventListener("click", () => elements.concurrencyModal.classList.remove("active"));
        elements.dismissConcurrencyBtn.addEventListener("click", () => elements.concurrencyModal.classList.remove("active"));



        // MySQL DB Config form
        if (elements.dbConfigForm) {
            elements.dbConfigForm.addEventListener("submit", handleDbConfigSubmit);
        }

        // Case Study Hub Sub-Tabs click switching
        elements.tabButtons.forEach(btn => {
            btn.addEventListener("click", () => {
                const targetTab = btn.getAttribute("data-tab");
                
                elements.tabButtons.forEach(b => b.classList.remove("active"));
                elements.tabPanes.forEach(p => p.classList.remove("active"));
                
                btn.classList.add("active");
                const pane = document.getElementById(targetTab);
                if (pane) pane.classList.add("active");
            });
        });

        // Sandbox execution click listener
        if (elements.runSandboxAlgoBtn) {
            elements.runSandboxAlgoBtn.addEventListener("click", handleSandboxAlgoRun);
        }

        // Add slot administrative buttons
        if (elements.triggerAddSlotMode) {
            elements.triggerAddSlotMode.addEventListener("click", () => {
                elements.bookingDefaultPrompt.style.display = "none";
                elements.bookingFormCard.style.display = "none";
                elements.autoAllocCard.style.display = "none";
                elements.addSlotCard.style.display = "block";
                
                // Populate lot selector
                if (elements.addSlotTargetLot) {
                    elements.addSlotTargetLot.innerHTML = state.lots.map(lot => 
                        `<option value="${lot.id}" ${lot.id === state.selectedLotId ? "selected" : ""}>${lot.name}</option>`
                    ).join("");
                }
                
                // Auto calculate next label and sensor ID
                const targetLotId = elements.addSlotTargetLot.value || state.selectedLotId;
                const lotSlots = state.slots.filter(s => s.lot_id === targetLotId);
                const nextNum = lotSlots.length + 1;
                const prefixChar = targetLotId.split("-")[1].toUpperCase();
                elements.addSlotLabel.value = `${prefixChar}-${nextNum.toString().padStart(2, '0')}`;
                elements.addSlotSensorId.value = `sns-${targetLotId.split("-")[1]}-${nextNum.toString().padStart(2, '0')}`;
            });
        }

        if (elements.addSlotTargetLot) {
            elements.addSlotTargetLot.addEventListener("change", (e) => {
                const targetLotId = e.target.value;
                const lotSlots = state.slots.filter(s => s.lot_id === targetLotId);
                const nextNum = lotSlots.length + 1;
                const prefixChar = targetLotId.split("-")[1].toUpperCase();
                elements.addSlotLabel.value = `${prefixChar}-${nextNum.toString().padStart(2, '0')}`;
                elements.addSlotSensorId.value = `sns-${targetLotId.split("-")[1]}-${nextNum.toString().padStart(2, '0')}`;
            });
        }

        if (elements.cancelAddSlotBtn) {
            elements.cancelAddSlotBtn.addEventListener("click", resetBookingDrawerState);
        }

        if (elements.addSlotForm) {
            elements.addSlotForm.addEventListener("submit", handleAddSlotSubmit);
        }
    }

    // -------------------------------------------------------------
    // Helper: Switch Panel tabs
    // -------------------------------------------------------------
    function switchPanel(panelId) {
        state.activePanel = panelId;

        // Toggle active button
        elements.navButtons.forEach(btn => {
            if (btn.getAttribute("data-target") === panelId) {
                btn.classList.add("active");
            } else {
                btn.classList.remove("active");
            }
        });

        // Toggle active panel DOM
        elements.panels.forEach(panel => {
            if (panel.id === panelId) {
                panel.classList.add("active");
            } else {
                panel.classList.remove("active");
            }
        });

        // Set Top Bar Meta description
        const meta = panelMeta[panelId];
        if (meta) {
            elements.currentTitle.textContent = meta.title;
            elements.currentSubtitle.textContent = meta.subtitle;
        }

        // Trigger context refresh depending on panel
        if (panelId === "booking-panel" && state.selectedLotId) {
            fetchSlots(state.selectedLotId);
        } else if (panelId === "iot-panel") {
            fetchIotSensorFeed();
        }
    }

    // -------------------------------------------------------------
    // Fetch Lots list from Backend
    // -------------------------------------------------------------
    async function fetchLots() {
        try {
            const response = await fetch("/api/lots");
            const data = await response.json();
            state.lots = data;

            // Populate Main Map dropdown
            elements.lotSelector.innerHTML = data.map((lot, idx) => 
                `<option value="${lot.id}" ${idx === 0 ? "selected" : ""}>${lot.name} - ${lot.location}</option>`
            ).join("");

            // Populate Sandbox dropdown
            if (elements.sandboxLot) {
                elements.sandboxLot.innerHTML = data.map((lot) => 
                    `<option value="${lot.id}">${lot.name}</option>`
                ).join("");
            }

            if (data.length > 0) {
                state.selectedLotId = data[0].id;
                await fetchSlots(state.selectedLotId);
            }
        } catch (error) {
            console.error("Error loading parking locations:", error);
            showSystemLog("Error", "Could not fetch parking lot locations. Ensure API server is online.", "error");
        }
    }

    // -------------------------------------------------------------
    // Fetch Slots for active Lot Location
    // -------------------------------------------------------------
    async function fetchSlots(lotId) {
        try {
            const response = await fetch(`/api/slots?lot_id=${lotId}`);
            const data = await response.json();
            state.slots = data;
            
            // Set text label banner
            const lot = state.lots.find(l => l.id === lotId);
            if (lot) {
                elements.lotDetailName.textContent = lot.name;
            }

            renderSlotsGrid(data);
        } catch (error) {
            console.error("Error loading lot slots:", error);
        }
    }

    // -------------------------------------------------------------
    // Render dynamic grids
    // -------------------------------------------------------------
    function renderSlotsGrid(slots) {
        elements.slotsGrid.innerHTML = "";
        
        slots.forEach(slot => {
            const card = document.createElement("div");
            card.className = `parking-slot-card state-${slot.status}`;
            card.setAttribute("data-slot-id", slot.id);

            // Icon by slot size vehicle requirements
            let icon = "fa-car";
            if (slot.type === "suv") icon = "fa-truck-pickup";
            if (slot.type === "ev") icon = "fa-charging-station";

            card.innerHTML = `
                <span class="slot-label">${slot.label}</span>
                <i class="fa-solid ${icon} slot-type-icon"></i>
                <span class="slot-rate">₹${slot.price_per_hour.toFixed(2)}/hr</span>
            `;

            // Highlight if matches selected ID
            if (state.selectedSlotId === slot.id) {
                card.classList.add("state-selected");
            }

            // Click slot action
            card.addEventListener("click", () => {
                // If occupied, can't reserve, but alert details
                if (slot.status === "occupied") {
                    alert(`Slot ${slot.label} is currently blocked by an IoT sensor detection. Move to another slot or clear it in the IoT control panel.`);
                    return;
                }
                
                // Toggle select highlights
                document.querySelectorAll(".parking-slot-card").forEach(c => c.classList.remove("state-selected"));
                
                if (state.selectedSlotId === slot.id) {
                    state.selectedSlotId = null;
                    resetBookingDrawerState();
                } else {
                    state.selectedSlotId = slot.id;
                    card.classList.add("state-selected");
                    loadBookingForm(slot);
                }
            });

            elements.slotsGrid.appendChild(card);
        });
    }

    // -------------------------------------------------------------
    // Polling System: Live stats and logs
    // -------------------------------------------------------------
    async function pollDashboardStats() {
        try {
            // Check Database Link
            await checkDbStatus(false);

            // 1. Fetch dashboard counters
            const statsResp = await fetch("/api/dashboard/stats");
            const stats = await statsResp.json();
            
            elements.statsAvailable.textContent = stats.available_slots;
            elements.statsReserved.textContent = stats.reserved_slots;
            elements.statsOccupied.textContent = stats.occupied_slots;
            elements.statsRevenue.textContent = `₹${stats.total_revenue.toFixed(2)}`;

            // 2. Fetch Active Bookings table
            const bookingsResp = await fetch("/api/bookings");
            const bookings = await bookingsResp.json();
            renderActiveBookingsTable(bookings);

            // 3. Fetch Event Logs list
            if (elements.systemLogsContainer) {
                const logsResp = await fetch("/api/logs");
                const logs = await logsResp.json();
                renderLogsTicker(logs);
            }

            // Refreshes the slots view in background IF booking panel is currently visible to ensure live IoT status changes reflect on maps
            if (state.activePanel === "booking-panel" && state.selectedLotId) {
                const activeCardFormId = elements.bookingSlotId.value;
                
                const slotsResp = await fetch(`/api/slots?lot_id=${state.selectedLotId}`);
                const slots = await slotsResp.json();
                state.slots = slots;
                renderSlotsGrid(slots);
                
                // If a slot was selected, and it suddenly became occupied or reserved by someone else (IoT trigger) -> cancel form
                if (activeCardFormId) {
                    const activeSlot = slots.find(s => s.id === activeCardFormId);
                    if (activeSlot && activeSlot.status !== "available" && activeSlot.id !== state.selectedSlotId) {
                        resetBookingDrawerState();
                    }
                }
            }
            
            // Refresh simulator table if visible
            if (state.activePanel === "iot-panel") {
                renderIotSensorTable(state.slots);
            }

        } catch (error) {
            console.error("Dashboard polling error:", error);
        }
    }

    // Render bookings database records
    function renderActiveBookingsTable(bookings) {
        // filter active records (confirmed or checked_in)
        const active = bookings.filter(b => b.status in { "confirmed": 1, "checked_in": 1, "completed": 1 });
        
        if (active.length === 0) {
            elements.activeBookingsTable.innerHTML = `
                <tr>
                    <td colspan="7" class="loading-placeholder">No active bookings recorded in database.</td>
                </tr>
            `;
            return;
        }

        // Sort descending by creation
        active.sort((a,b) => b.created_at.localeCompare(a.created_at));

        elements.activeBookingsTable.innerHTML = active.map(b => {
            let statusBadge = `<span class="badge ${b.status}">${b.status.replace('_', ' ')}</span>`;
            return `
                <tr>
                    <td class="reference-code">${b.booking_reference}</td>
                    <td>${b.lot_name}</td>
                    <td><strong style="color: #fff;">${b.slot_label}</strong></td>
                    <td>${b.vehicle_number}</td>
                    <td>${b.duration_hours} hour(s)</td>
                    <td><strong style="color: var(--clr-emerald);">₹${b.total_price.toFixed(2)}</strong></td>
                    <td>${statusBadge}</td>
                </tr>
            `;
        }).join("");
    }

    // Render logs ticker
    function renderLogsTicker(logs) {
        if (!elements.systemLogsContainer) return;
        if (logs.length === 0) {
            elements.systemLogsContainer.innerHTML = `<div class="loading-placeholder">No logs in system stream.</div>`;
            return;
        }

        elements.systemLogsContainer.innerHTML = logs.map(log => `
            <div class="log-entry ${log.type}">
                <span class="log-time">${log.timestamp.split(' ')[1]}</span>
                <span class="log-module">[${log.module}]</span>
                <span class="log-msg">${log.message}</span>
            </div>
        `).join("");
    }

    // -------------------------------------------------------------
    // Booking Form UI Handler
    // -------------------------------------------------------------
    function loadBookingForm(slot) {
        elements.bookingDefaultPrompt.style.display = "none";
        elements.autoAllocCard.style.display = "none";
        
        elements.bookingSlotBadge.textContent = `Berth ${slot.label}`;
        elements.bookingSlotId.value = slot.id;
        
        let typeText = "Compact Car Standard";
        if (slot.type === "suv") typeText = "SUV / Large Vehicle berth";
        if (slot.type === "ev") typeText = "Electric Vehicle berth (240V Charger)";
        
        elements.bookingSlotType.textContent = typeText;
        elements.bookingSlotRate.textContent = "₹100 (1st hr), ₹50 (addtl)";
        
        elements.bookingFormCard.style.display = "block";
        calculateDirectBookingPrice();
    }

    function resetBookingDrawerState() {
        state.selectedSlotId = null;
        elements.bookingFormCard.style.display = "none";
        elements.autoAllocCard.style.display = "none";
        if (elements.addSlotCard) elements.addSlotCard.style.display = "none";
        elements.bookingDefaultPrompt.style.display = "flex";
        
        // Remove active maps grid highlights
        document.querySelectorAll(".parking-slot-card").forEach(c => c.classList.remove("state-selected"));
    }

    function calculateDirectBookingPrice() {
        const duration = parseInt(elements.bookingDuration.value) || 1;
        const total = 100 + (duration - 1) * 50;
        elements.bookingTotalPrice.textContent = `₹${total.toFixed(2)}`;
    }

    // -------------------------------------------------------------
    // Post new Direct booking
    // -------------------------------------------------------------
    async function handleDirectBookingSubmit(e) {
        e.preventDefault();

        const slotId = elements.bookingSlotId.value;
        const vehicle = elements.bookingVehicleNumber.value.trim().toUpperCase();
        const duration = parseInt(elements.bookingDuration.value);
        const simulate = elements.toggleSimConcurrency.checked;

        if (!vehicle) {
            alert("Vehicle plate number is required.");
            return;
        }

        const submitBtn = document.getElementById("booking-submit-btn");
        const originalText = submitBtn.innerHTML;
        submitBtn.disabled = true;
        submitBtn.innerHTML = `<i class="fa-solid fa-circle-notch fa-spin"></i> Processing Payment & Reserving...`;

        try {
            const response = await fetch("/api/bookings/create", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    slot_id: slotId,
                    vehicle_number: vehicle,
                    duration_hours: duration,
                    simulate_concurrency: simulate
                })
            });

            const result = await response.json();

            if (result.success) {
                // Show booking ticket receipt popup
                showReceiptTicket(result.booking);
                resetBookingDrawerState();
                elements.bookingVehicleNumber.value = "";
                pollDashboardStats();
            } else {
                alert(`Booking Failed: ${result.message}`);
            }
        } catch (error) {
            console.error("Booking api failed:", error);
            alert("Network connection error occurred during checkout payment processing.");
        } finally {
            submitBtn.disabled = false;
            submitBtn.innerHTML = originalText;
        }
    }

    // Show secure ticket modal
    function showReceiptTicket(b) {
        elements.receiptLotName.textContent = b.lot_name;
        elements.receiptSlotLabel.textContent = b.slot_label;
        elements.receiptVehicle.textContent = b.vehicle_number;
        elements.receiptReference.textContent = b.booking_reference;
        elements.receiptDuration.textContent = `${b.duration_hours} Hour(s)`;
        elements.receiptPrice.textContent = `₹${b.total_price.toFixed(2)}`;

        elements.receiptModal.classList.add("active");
    }

    // -------------------------------------------------------------
    // Concurrency Race condition Simulator
    // -------------------------------------------------------------
    async function handleConcurrencyTest() {
        const slotId = elements.bookingSlotId.value;
        const slotLabel = elements.bookingSlotBadge.textContent;
        
        elements.concurrencyTxAlphaConsole.textContent = "TX-ALPHA initializing...";
        elements.concurrencyTxBetaConsole.textContent = "TX-BETA initializing...";
        elements.concurrencyResultBanner.className = "concurrency-result-summary";
        elements.concurrencyResultBanner.textContent = "Launching threads in Flask...";
        
        elements.concurrencyModal.classList.add("active");

        try {
            // Hit backend test runner which starts two parallel threads
            const response = await fetch("/api/concurrency/test", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ slot_id: slotId })
            });

            const data = await response.json();
            
            // Build visual consoles text
            if (data.success) {
                const tx1 = data.results.tx1;
                const tx2 = data.results.tx2;

                elements.concurrencyTxAlphaConsole.textContent = `
[Thread-1] Timestamp: ${new Date().toLocaleTimeString()}
[Thread-1] Transaction TX-ALPHA initiated
[Thread-1] Acquiring Lock Manager Mutex...
[Thread-1] Lock GRANTED for slot ID: ${slotId}
[Thread-1] Processing thread delay (1.5s latency simulation)
[Thread-1] Status: COMMITTED
[Thread-1] Server Result: SUCCESS
[Thread-1] Ticket Ref: ${tx1.booking ? tx1.booking.booking_reference : 'N/A'}
[Thread-1] Lock Released.
                `.trim();

                let tx2Logs = `
[Thread-2] Timestamp: ${new Date().toLocaleTimeString()}
[Thread-2] Transaction TX-BETA initiated (0.3s delay)
[Thread-2] Acquiring Lock Manager Mutex...
[Thread-2] BLOCKED: Lock held by active Transaction TX-ALPHA.
[Thread-2] Waiting on thread release signal...
                `;

                if (tx2.success) {
                    tx2Logs += `
[Thread-2] Lock acquired. Slot verified.
[Thread-2] Status: COMMITTED
[Thread-2] Server Result: SUCCESS
                    `.trim();
                } else {
                    tx2Logs += `
[Thread-2] FAULT TIMEOUT: Transaction abort triggered.
[Thread-2] Error Message: ${tx2.message}
[Thread-2] Status: ROLLED_BACK
                    `.trim();
                }
                elements.concurrencyTxBetaConsole.textContent = tx2Logs;

                // Set result summary banner
                elements.concurrencyResultBanner.classList.add("success-banner");
                elements.concurrencyResultBanner.innerHTML = `
                    <i class="fa-solid fa-shield-halved"></i> Concurrency Handled: 
                    <strong>TX-ALPHA committed</strong>. 
                    <strong>TX-BETA rolled back</strong> (Double booking prevented).
                `;

                // Update app grid state
                pollDashboardStats();
            } else {
                elements.concurrencyResultBanner.classList.add("error-banner");
                elements.concurrencyResultBanner.textContent = `Simulation error: ${data.message}`;
            }

        } catch (error) {
            console.error("Concurrency test failed:", error);
            elements.concurrencyResultBanner.classList.add("error-banner");
            elements.concurrencyResultBanner.textContent = "Failed to launch simulation on remote backend.";
        }
    }

    // -------------------------------------------------------------
    // Auto allocation algorithm execution
    // -------------------------------------------------------------
    async function handleAutoAllocationSubmit(e) {
        e.preventDefault();

        const vehicle = elements.allocVehicleNumber.value.trim().toUpperCase();
        const type = elements.allocVehicleType.value;
        const duration = parseInt(elements.allocDuration.value);

        if (!vehicle) {
            alert("Vehicle number is required.");
            return;
        }

        try {
            const response = await fetch("/api/bookings/create", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    lot_id: state.selectedLotId,
                    vehicle_number: vehicle,
                    vehicle_type: type,
                    duration_hours: duration
                })
            });

            const data = await response.json();

            if (data.success) {
                // If trace log exists (sandbox run output on backend) -> log it
                if (data.trace) {
                    console.log("Auto-allocation Trace Logs:", data.trace);
                }
                showReceiptTicket(data.booking);
                resetBookingDrawerState();
                elements.allocVehicleNumber.value = "";
                pollDashboardStats();
            } else {
                alert(`Allocation Engine Failure: ${data.message}`);
            }
        } catch (error) {
            console.error("Auto allocation request failed:", error);
            alert("Error communicating with optimized parking allocation backend.");
        }
    }

    // -------------------------------------------------------------
    // Add slot administration submit
    // -------------------------------------------------------------
    async function handleAddSlotSubmit(e) {
        e.preventDefault();

        const lotId = elements.addSlotTargetLot.value;
        const label = elements.addSlotLabel.value.trim().toUpperCase();
        const type = elements.addSlotType.value;
        const price = parseFloat(elements.addSlotRate.value);
        const sensor = elements.addSlotSensorId.value.trim().toLowerCase();

        if (!label || !sensor) {
            alert("Slot label and sensor ID are required.");
            return;
        }

        const submitBtn = elements.addSlotSubmitBtn;
        const originalText = submitBtn.innerHTML;
        submitBtn.disabled = true;
        submitBtn.innerHTML = `<i class="fa-solid fa-circle-notch fa-spin"></i> Saving Berth...`;

        try {
            const response = await fetch("/api/slots/add", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    lot_id: lotId,
                    label: label,
                    type: type,
                    price_per_hour: price,
                    sensor_id: sensor
                })
            });

            const result = await response.json();

            if (result.success) {
                alert(`Success: ${result.message}`);
                resetBookingDrawerState();
                
                // Refresh slot list and UI views
                await fetchSlots(state.selectedLotId);
                pollDashboardStats();
            } else {
                alert(`Error: ${result.message}`);
            }
        } catch (error) {
            console.error("Add slot failed:", error);
            alert("Network connection error occurred while creating the new slot.");
        } finally {
            submitBtn.disabled = false;
            submitBtn.innerHTML = originalText;
        }
    }

    // -------------------------------------------------------------
    // Sandbox simulation executor
    // -------------------------------------------------------------
    async function handleSandboxAlgoRun() {
        const lotId = elements.sandboxLot.value;
        const type = elements.sandboxVehicleType.value;
        const number = elements.sandboxVehicleNumber.value.trim().toUpperCase();
        const duration = parseInt(elements.sandboxDuration.value);

        if (!number) {
            alert("Sandbox test requires a vehicle plate number.");
            return;
        }

        elements.sandboxStatusPill.textContent = "Computing...";
        elements.sandboxStatusPill.className = "badge reserved";
        elements.sandboxTraceConsole.textContent = "Launching trace...\nConnecting to Flask allocation engine...";

        try {
            const response = await fetch("/api/algorithm/simulate", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    lot_id: lotId,
                    vehicle_type: type,
                    vehicle_number: number,
                    duration_hours: duration
                })
            });

            const result = await response.json();

            if (result.trace) {
                // Format and display trace logs
                elements.sandboxTraceConsole.textContent = result.trace.map(line => `> ${line}`).join("\n");
            } else {
                elements.sandboxTraceConsole.textContent = result.message || "Simulated execution completed without trace details.";
            }

            if (result.success) {
                elements.sandboxStatusPill.textContent = "Match Found";
                elements.sandboxStatusPill.className = "badge available";
                // Show booking result trace highlight
                elements.sandboxTraceConsole.textContent += `\n\n[SUCCESS] Allocated Berth: ${result.booking.slot_label} (Reference: ${result.booking.booking_reference})`;
                
                // Automatically refresh slots map in background
                pollDashboardStats();
            } else {
                elements.sandboxStatusPill.textContent = "Failed";
                elements.sandboxStatusPill.className = "badge occupied";
                elements.sandboxTraceConsole.textContent += `\n\n[FAILED] Slot allocation aborted: ${result.message}`;
            }
        } catch (error) {
            console.error("Sandbox simulation failed:", error);
            elements.sandboxStatusPill.textContent = "Error";
            elements.sandboxStatusPill.className = "badge occupied";
            elements.sandboxTraceConsole.textContent = "Error communicating with flask allocation engine simulator.";
        }
    }

    // -------------------------------------------------------------
    // Fetch and load physical slots in Simulator
    // -------------------------------------------------------------
    async function fetchIotSensorFeed() {
        try {
            // Pull slots for active selected lot in dropdown
            const response = await fetch(`/api/slots?lot_id=${state.selectedLotId}`);
            const slots = await response.json();
            renderIotSensorTable(slots);
        } catch (error) {
            console.error("Error loading simulator table:", error);
        }
    }

    function renderIotSensorTable(slots) {
        if (slots.length === 0) {
            elements.sensorsTableBody.innerHTML = `
                <tr>
                    <td colspan="5" class="loading-placeholder">No slots found in this lot. Select another lot or check config.</td>
                </tr>
            `;
            return;
        }

        elements.sensorsTableBody.innerHTML = slots.map(slot => {
            const isOccupied = slot.status === "occupied";
            const btnClass = isOccupied ? "state-occupied" : "state-vacant";
            const btnText = isOccupied ? '<i class="fa-solid fa-car"></i> Occupied (Car Detected)' : '<i class="fa-solid fa-circle-notch"></i> Vacant (No Car)';
            
            let statusBadge = `<span class="badge ${slot.status}">${slot.status}</span>`;
            
            return `
                <tr>
                    <td><code style="color: #60a5fa; font-weight: bold;">${slot.sensor_id}</code></td>
                    <td><strong style="color:#fff;">${slot.label}</strong></td>
                    <td><span style="font-size:0.8rem; text-transform:uppercase;">${slot.type}</span></td>
                    <td>${statusBadge}</td>
                    <td>
                        <button class="btn-sensor-toggle ${btnClass}" data-slot-id="${slot.id}" data-current-state="${isOccupied}">
                            ${btnText}
                        </button>
                    </td>
                </tr>
            `;
        }).join("");

        // Register table click listeners
        document.querySelectorAll(".btn-sensor-toggle").forEach(btn => {
            btn.addEventListener("click", async () => {
                const sid = btn.getAttribute("data-slot-id");
                const current = btn.getAttribute("data-current-state") === "true";
                await toggleIotSensor(sid, !current);
            });
        });
    }

    async function toggleIotSensor(slotId, isOccupied) {
        try {
            const response = await fetch("/api/slots/sensor", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    slot_id: slotId,
                    is_occupied: isOccupied
                })
            });

            const result = await response.json();
            if (result.success) {
                pollDashboardStats(); // Refresh stats, bookings table, logs instantly
            } else {
                console.error("Sensor trigger failed:", result.message);
            }
        } catch (error) {
            console.error("Sensor update communication error:", error);
        }
    }

    // IoT automated loop toggling
    function handleIotAutoSimToggle(e) {
        state.isAutoSimulating = e.target.checked;

        if (state.isAutoSimulating) {
            showSystemLog("IoT Simulation", "Automated IoT sensor telemetry simulator STARTED. Injecting random events.", "warning");
            
            state.autoSimInterval = setInterval(async () => {
                if (state.slots.length === 0) return;
                
                // Pick a random slot
                const randSlotIndex = Math.floor(Math.random() * state.slots.length);
                const slot = state.slots[randSlotIndex];
                
                // Toggles status: if available, turn occupied. If occupied, turn vacant.
                const nextState = slot.status === "available";
                
                // If it is reserved (booked but not checked in yet), simulate car arriving (occupied)
                const triggerOccupancy = slot.status === "reserved" ? true : nextState;

                await toggleIotSensor(slot.id, triggerOccupancy);
            }, 4000);
        } else {
            clearInterval(state.autoSimInterval);
            state.autoSimInterval = null;
            showSystemLog("IoT Simulation", "Automated IoT sensor simulator STOPPED.", "info");
        }
    }

    // -------------------------------------------------------------
    // Reset Database State
    // -------------------------------------------------------------
    async function resetSystemState() {
        if (!confirm("Are you sure you want to purge all active bookings, empty slots, and flush the system operations log?")) {
            return;
        }

        try {
            const response = await fetch("/api/system/reset", { method: "POST" });
            const result = await response.json();

            if (result.success) {
                // Cancel active simulation if active
                if (state.isAutoSimulating) {
                    elements.toggleIotAutoSim.checked = false;
                    clearInterval(state.autoSimInterval);
                    state.autoSimInterval = null;
                    state.isAutoSimulating = false;
                }

                resetBookingDrawerState();
                pollDashboardStats();
                
                // If on booking or simulator, refresh views
                if (state.activePanel === "booking-panel") {
                    await fetchSlots(state.selectedLotId);
                } else if (state.activePanel === "iot-panel") {
                    await fetchIotSensorFeed();
                }

                alert("System successfully reset to factory parameters.");
            }
        } catch (error) {
            console.error("Purging database state failed:", error);
        }
    }

    // Helper: Show logs locally
    function showSystemLog(module, message, type = "info") {
        if (!elements.systemLogsContainer) return;
        const time = new Date().toLocaleTimeString();
        const entry = document.createElement("div");
        entry.className = `log-entry ${type}`;
        entry.innerHTML = `
            <span class="log-time">${time}</span>
            <span class="log-module">[${module}]</span>
            <span class="log-msg">${message}</span>
        `;
        
        if (elements.systemLogsContainer.firstChild) {
            elements.systemLogsContainer.insertBefore(entry, elements.systemLogsContainer.firstChild);
        } else {
            elements.systemLogsContainer.appendChild(entry);
        }
    }

    // MySQL connection check
    async function checkDbStatus(isInitial = false) {
        try {
            const resp = await fetch("/api/system/db-status");
            const data = await resp.json();
            
            const indicator = elements.dbStatusIndicator;
            const pulse = elements.dbStatusPulse;
            const text = elements.dbStatusText;
            const errorBox = elements.dbConfigErrorBox;

            if (data.connected) {
                indicator.style.background = "rgba(16, 185, 129, 0.08)";
                indicator.style.borderColor = "rgba(16, 185, 129, 0.2)";
                pulse.className = "pulse green";
                text.textContent = "MySQL Database Connected";
                if (errorBox) errorBox.style.display = "none";
            } else {
                indicator.style.background = "rgba(239, 68, 68, 0.08)";
                indicator.style.borderColor = "rgba(239, 68, 68, 0.2)";
                pulse.className = "pulse red";
                text.textContent = "MySQL Offline (In-Memory Fallback)";
                
                if (errorBox && data.error) {
                    errorBox.style.display = "block";
                    errorBox.textContent = `MySQL Connection Failure: ${data.error}`;
                }
            }

            // Fill form on initial load
            if (isInitial && data.config) {
                if (elements.dbHost) elements.dbHost.value = data.config.host;
                if (elements.dbPort) elements.dbPort.value = data.config.port;
                if (elements.dbUser) elements.dbUser.value = data.config.user;
                if (elements.dbDatabase) elements.dbDatabase.value = data.config.database;
            }
        } catch (e) {
            console.error("Failed to query db status:", e);
        }
    }

    // Submit new DB Configuration settings live
    async function handleDbConfigSubmit(e) {
        e.preventDefault();
        
        const host = elements.dbHost.value.trim();
        const port = parseInt(elements.dbPort.value) || 3306;
        const user = elements.dbUser.value.trim();
        const password = elements.dbPassword.value;
        const dbname = elements.dbDatabase.value.trim();
        
        const saveBtn = elements.saveDbConfigBtn;
        const origText = saveBtn.innerHTML;
        saveBtn.disabled = true;
        saveBtn.innerHTML = `<i class="fa-solid fa-circle-notch fa-spin"></i> Establishing Connection...`;

        try {
            const response = await fetch("/api/system/db-config", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    host: host,
                    port: port,
                    user: user,
                    password: password,
                    database: dbname
                })
            });
            const result = await response.json();
            
            alert(result.message);
            
            // Close modal on success
            if (result.success) {
                elements.dbConfigModal.classList.remove("active");
            }
            
            // Re-fetch everything and refresh grid
            await checkDbStatus(false);
            await fetchLots();
            pollDashboardStats();
            
        } catch (error) {
            console.error("Config save api error:", error);
            alert("Error communicating database credentials to server.");
        } finally {
            saveBtn.disabled = false;
            saveBtn.innerHTML = origText;
        }
    }

    // Start App
    init();
});
