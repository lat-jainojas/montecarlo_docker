# Simple SITL Test System

Three simple files to run SITL with 5 vehicles at 5x speedup, execute takeoff + arm mission, and log flight data.

## Files

1. **`simple_commander.py`** - Sends MODE TAKEOFF and ARM commands
2. **`simple_logger.py`** - Logs flight data at high rate (10 Hz) to CSV
3. **`run_sitl_test.py`** - Main orchestrator (run this!)

## Usage

### Basic Usage

Simply run:

```bash
python3 run_sitl_test.py
```

The script will automatically search for ArduPilot in:
- Current directory
- Parent directory  
- ~/ardupilot
- /home/$USER/ardupilot

### Advanced Options

```bash
# Specify ArduPilot path manually
python3 run_sitl_test.py --ardupilot-path /path/to/ardupilot

# Custom flight duration (default: 40 seconds)
python3 run_sitl_test.py --duration 60

# Custom pre-arm wait time (default: 25 seconds)
python3 run_sitl_test.py --pre-arm-wait 30

# Custom speedup factor (default: 5x)
python3 run_sitl_test.py --speedup 10

# Combine options
python3 run_sitl_test.py --duration 60 --pre-arm-wait 30 --speedup 5
```

### What It Does

1. ✅ Finds ArduPilot installation automatically
2. ✅ Starts SITL with 5 ArduPlane vehicles at 5x speedup
3. ✅ **Spawns vehicles with position offsets** (~10m apart in a line)
4. ✅ Opens **map** and **console** windows
5. ✅ Waits for all vehicles to come online
6. ✅ Connects commander and logger with **heartbeat monitoring**
7. ✅ **Starts continuous logging** (from start to finish)
8. ✅ **SEQUENTIALLY** sets TAKEOFF mode (with heartbeat verification)
9. ✅ **Waits 25 seconds** (simulation runs, logging captures all data)
10. ✅ **SEQUENTIALLY ARMs each vehicle:**
    - ARM vehicle (verify via heartbeat)
    - Plane automatically begins takeoff (TAKEOFF mode + ARM = takeoff)
11. ✅ Continues flight for 15 more seconds
12. ✅ **Saves logs to timestamped subfolder**
13. ✅ Clean shutdown

**Mission Timeline:**
- `t=0s`: **TAKEOFF mode** set sequentially (Vehicle 1 → 2 → 3 → 4 → 5), **logging starts**
- `t=0-25s`: Simulation runs (unarmed), all data logged
- `t=25s`: **ARM vehicles sequentially** (planes takeoff automatically when armed):
  - Vehicle 1: ARM → verify → begins takeoff
  - Vehicle 2: ARM → verify → begins takeoff
  - Vehicle 3: ARM → verify → begins takeoff
  - Vehicle 4: ARM → verify → begins takeoff
  - Vehicle 5: ARM → verify → begins takeoff
- `t=25-40s`: Armed flight continues
- `t=40s`: Mission complete, **logs saved in timestamped subfolder**

**Proper Heartbeat Monitoring:**
- Subscribes to heartbeat messages for each vehicle
- Real-time status tracking (mode, armed state)
- Each command verified via heartbeat before proceeding
- 3 retry attempts per command for reliability

## Output

Flight logs are saved in **timestamped subfolders** under `flight_logs/`:

```
flight_logs/
├── run_20251010_143022/    # First run
│   ├── vehicle_1_log.csv
│   ├── vehicle_2_log.csv
│   ├── vehicle_3_log.csv
│   ├── vehicle_4_log.csv
│   └── vehicle_5_log.csv
├── run_20251010_144530/    # Second run
│   ├── vehicle_1_log.csv
│   └── ...
└── run_20251010_150112/    # Third run
    └── ...
```

**Each run creates a new folder** so logs never overwrite previous data!

### Log Format

Each CSV contains **complete rows** logged at up to **100 Hz** (data-driven) with all fields:
- `timestamp` - Unix timestamp (real time)
- `time_boot_ms` - Time since system boot in milliseconds (from SYSTEM_TIME @ 50 Hz)
- `vehicle_id` - Vehicle ID (1-5)
- `mode` - Flight mode number (from HEARTBEAT @ 10 Hz)
- `armed` - Armed status (True/False, from HEARTBEAT @ 10 Hz)
- `lat`, `lon` - GPS coordinates (degrees, from GLOBAL_POSITION_INT @ 50 Hz)
- `alt` - Altitude (meters, from GLOBAL_POSITION_INT @ 50 Hz)
- `roll`, `pitch`, `yaw` - Attitude (degrees, from ATTITUDE @ **100 Hz**)
- `airspeed`, `groundspeed` - Speed data (m/s, from VFR_HUD @ 50 Hz)

**Expected entries:** ~3000-4000 rows for 40 second mission (depends on actual message arrival rate)

The logger uses **MAV_CMD_SET_MESSAGE_INTERVAL** to request ultra-high rates for each message type. Logs are written **only when NEW data arrives** (data-driven, no duplicates) by checking if ANY key field (roll/pitch/yaw/position/mode/time) has changed, with a maximum rate of 100 Hz for the finest possible attitude tracking. This ensures consistent logging even if individual message types (like SYSTEM_TIME) are spotty.

**Note:** Logs capture the entire mission including both pre-arm (unarmed) and post-arm (armed) phases.

## Requirements

- ArduPilot installed in `~/ardupilot`
- Python 3.7+
- pymavlink: `pip install pymavlink`

## Visual Interface

When SITL starts, you'll see:
- 🗺️ **Map Window** - Shows all 5 vehicles' positions in real-time
- 💻 **Console Window** - MAVProxy console for manual commands (if needed)

Both windows open automatically and let you visually track the mission progress!

That's it! 🚁

