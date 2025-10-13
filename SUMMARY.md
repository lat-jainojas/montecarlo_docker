# SITL Flight Logger - Final System Summary

## Quick Start

```bash
python3 run_sitl_test.py
```

## Mission Flow (Simple & Fast)

1. **Start SITL** - 5 ArduPlane vehicles spawn with position offsets
2. **Start Logger** - Continuous logging begins
3. **Set TAKEOFF Mode** - Sequential with heartbeat verification (Vehicle 1→2→3→4→5)
4. **ARM All Vehicles** - Sequential with heartbeat verification (Vehicle 1→2→3→4→5)
5. **Fly 40 seconds** - All data logged continuously
6. **Stop & Save** - Logs saved to timestamped subfolder

**No waiting between steps!** Fast and efficient.

## CSV Log Format

Each vehicle gets its own CSV file with these columns:

| Column | Description | Source Message | Units |
|--------|-------------|----------------|-------|
| `timestamp` | Unix timestamp | System time | seconds |
| `time_boot_ms` | Time since boot | SYSTEM_TIME | milliseconds |
| `vehicle_id` | Vehicle system ID | Message source | 1-5 |
| `mode` | Flight mode | HEARTBEAT | mode number |
| `armed` | Armed status | HEARTBEAT | True/False |
| `lat` | Latitude | GLOBAL_POSITION_INT | degrees |
| `lon` | Longitude | GLOBAL_POSITION_INT | degrees |
| `alt` | Altitude (relative) | GLOBAL_POSITION_INT | meters |
| `roll` | Roll angle | ATTITUDE | degrees |
| `pitch` | Pitch angle | ATTITUDE | degrees |
| `yaw` | Yaw angle | ATTITUDE | degrees |
| `airspeed` | Airspeed | VFR_HUD | m/s |
| `groundspeed` | Groundspeed | VFR_HUD | m/s |

## Log File Structure

```
flight_logs/
└── run_20251010_143022/
    ├── vehicle_1_log.csv  (~2000 rows at 50 Hz)
    ├── vehicle_2_log.csv  (~2000 rows at 50 Hz)
    ├── vehicle_3_log.csv  (~2000 rows at 50 Hz)
    ├── vehicle_4_log.csv  (~2000 rows at 50 Hz)
    └── vehicle_5_log.csv  (~2000 rows at 50 Hz)
```

**Each run creates a new timestamped folder** - previous data never overwritten!

## Heartbeat Monitoring

The commander properly monitors each vehicle's status via its **unique heartbeat**:

```python
# Each vehicle tracked separately by system ID
self.vehicle_modes[vehicle_id] = msg.custom_mode
self.vehicle_armed[vehicle_id] = (msg.base_mode & MAV_MODE_FLAG_SAFETY_ARMED) != 0
```

**Verification for every command:**
- Set TAKEOFF mode → Wait for heartbeat confirmation
- ARM vehicle → Wait for heartbeat confirmation
- 3 retry attempts per command
- Status displayed before each ARM attempt

## Key Features

✅ **Proper heartbeat monitoring** - Each vehicle tracked by unique system ID
✅ **Sequential commanding** - One vehicle at a time with verification
✅ **Ultra high-frequency logging** - 50 Hz attitude tracking (20ms intervals!)
✅ **Per-message rate control** - Uses MAV_CMD_SET_MESSAGE_INTERVAL for precise rates
✅ **Complete data rows** - All fields synchronized, no fragmentation
✅ **Timestamped folders** - Never overwrite previous runs
✅ **Position offsets** - Vehicles spawn ~10m apart
✅ **Fast execution** - No unnecessary waiting
✅ **System time tracking** - Both Unix time and boot time logged

## Files

1. **`simple_commander.py`** (165 lines)
   - Heartbeat subscription and monitoring
   - Per-vehicle status tracking
   - Sequential commanding with retry logic

2. **`simple_logger.py`** (271 lines)
   - Timestamped subfolder creation
   - Multi-message data accumulation
   - Data-driven logging (max 100 Hz, no duplicates)
   - Multi-field change detection (roll/pitch/yaw/position/mode/time)
   - Robust to spotty message delivery
   - MAV_CMD_SET_MESSAGE_INTERVAL for per-message rate control
   - ATTITUDE @ 100 Hz, Position/Speed @ 50 Hz, Heartbeat @ 10 Hz
   - SYSTEM_TIME integration at 50 Hz

3. **`run_sitl_test.py`** (284 lines)
   - SITL startup with offsets
   - Mission orchestration
   - Clean shutdown

## Command Line Options

```bash
# Default: 40s flight
python3 run_sitl_test.py

# Custom duration
python3 run_sitl_test.py --duration 60

# Custom speedup
python3 run_sitl_test.py --speedup 10

# Specify ArduPilot path
python3 run_sitl_test.py --ardupilot-path /path/to/ardupilot
```

## Expected Console Output

```
🚁 SITL Test Runner
   Vehicles: 5
   Speedup: 5x
   Sequence: TAKEOFF → ARM → Fly 40s
   Duration: 40s

🚀 Starting SITL...
✅ All 5 vehicles ready!

🎯 Starting Sequential Mission for 5 vehicles
   Phase 1: Set TAKEOFF mode for all
   Phase 2: ARM all immediately

============================================================
PHASE 1: Setting TAKEOFF mode (sequential)
============================================================
📤 Setting TAKEOFF mode for Vehicle 1...
  ✅ Vehicle 1: TAKEOFF mode confirmed
[... vehicles 2-5 ...]

✅ TAKEOFF mode: 5/5 vehicles

============================================================
PHASE 2: ARM vehicles (they will takeoff immediately)
============================================================

--- Vehicle 1 ---
  Status: Mode=13, Armed=False
🔧 Arming Vehicle 1...
  ✅ Vehicle 1: ARMED confirmed
  🛫 Vehicle 1 beginning takeoff

[... vehicles 2-5 ...]

✅ Mission complete: 5/5 vehicles armed and taking off

============================================================
PHASE 3: Flight Phase - 40s
============================================================
✈️ 5/5 vehicles flying...
   📊 Logger capturing all data...

  ⏱️  Flight time: 5.0s / 40s (remaining: 35.0s)
  ⏱️  Flight time: 10.0s / 40s (remaining: 30.0s)
[...]
  ⏱️  Flight time: 40.0s / 40s (remaining: 0.0s)

🎉 Mission complete! 5/5 vehicles completed 40s flight

📊 Finalizing logs...
✅ Vehicle 1: 2005 entries → flight_logs/run_20251010_143022/vehicle_1_log.csv
✅ Vehicle 2: 1998 entries → flight_logs/run_20251010_143022/vehicle_2_log.csv
✅ Vehicle 3: 2010 entries → flight_logs/run_20251010_143022/vehicle_3_log.csv
✅ Vehicle 4: 2001 entries → flight_logs/run_20251010_143022/vehicle_4_log.csv
✅ Vehicle 5: 1995 entries → flight_logs/run_20251010_143022/vehicle_5_log.csv
✅ Logging stopped - all files saved
   (50 Hz logging = 2.5x more data than before!)
```

## System Architecture

```
┌─────────────────┐
│   run_sitl_test │  Main orchestrator
└────────┬────────┘
         │
    ┌────┴────┐
    │         │
┌───▼────┐ ┌─▼──────┐
│ simple │ │ simple │
│ commander│ │ logger │
└───┬────┘ └─┬──────┘
    │        │
    │ MAVLink│
    ▼        ▼
┌──────────────────┐
│  SITL (5 planes) │
└──────────────────┘
```

**Commander**: Sends commands with heartbeat verification
**Logger**: Listens to all messages, accumulates state, writes CSV
**Both**: Connected to same MAVLink UDP port (14550)

## Perfect For

- ✅ Monte Carlo testing
- ✅ Flight data analysis
- ✅ Multi-vehicle testing
- ✅ Controller validation
- ✅ Simulation studies

Simple, fast, and reliable! 🚁✨

