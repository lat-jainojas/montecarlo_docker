# HEARTBEAT Message Handling - FIXED ✅

## Problem

The previous implementation was not properly checking the HEARTBEAT message fields according to the MAVLink specification.

## MAVLink HEARTBEAT Message Specification

```
Field Name       Type      Values        Description
------------------------------------------------------------------------
type             uint8_t   MAV_TYPE      Vehicle or component type
autopilot        uint8_t   MAV_AUTOPILOT Autopilot type
base_mode        uint8_t   MAV_MODE_FLAG System mode bitmap (FLAGS!)
custom_mode      uint32_t                Autopilot-specific mode number
system_status    uint8_t   MAV_STATE     System status (UNINIT, BOOT, ACTIVE, etc.)
mavlink_version  uint8_t                 MAVLink version
```

## Key Understanding

### 1. **base_mode** is a BITMAP of flags
```python
MAV_MODE_FLAG_CUSTOM_MODE_ENABLED = 1    # Bit 0 (0x01)
MAV_MODE_FLAG_TEST_ENABLED = 2           # Bit 1 (0x02)
MAV_MODE_FLAG_AUTO_ENABLED = 4           # Bit 2 (0x04)
MAV_MODE_FLAG_GUIDED_ENABLED = 8         # Bit 3 (0x08)
MAV_MODE_FLAG_STABILIZE_ENABLED = 16     # Bit 4 (0x10)
MAV_MODE_FLAG_HIL_ENABLED = 32           # Bit 5 (0x20)
MAV_MODE_FLAG_MANUAL_INPUT_ENABLED = 64  # Bit 6 (0x40)
MAV_MODE_FLAG_SAFETY_ARMED = 128         # Bit 7 (0x80) ← ARMED STATUS!
```

### 2. **custom_mode** is ONLY valid when CUSTOM_MODE_ENABLED flag is set
- ArduPilot uses `custom_mode` to store its flight modes (0=MANUAL, 13=TAKEOFF, etc.)
- We MUST check if `base_mode & MAV_MODE_FLAG_CUSTOM_MODE_ENABLED` before using it

### 3. **system_status** indicates vehicle state
```python
MAV_STATE_UNINIT = 0            # Uninitialized
MAV_STATE_BOOT = 1              # Booting up
MAV_STATE_CALIBRATING = 2       # Calibrating
MAV_STATE_STANDBY = 3           # Standby (ready to arm)
MAV_STATE_ACTIVE = 4            # Active (armed and flying)
MAV_STATE_CRITICAL = 5          # Critical
MAV_STATE_EMERGENCY = 6         # Emergency
MAV_STATE_POWEROFF = 7          # Powering off
MAV_STATE_FLIGHT_TERMINATION = 8 # Flight termination
```

## What Was Fixed

### In `simple_commander.py`

#### ✅ Proper base_mode Flag Checking
```python
def update_heartbeats(self, timeout: float = 0.5):
    """Update vehicle states from heartbeat messages"""
    if msg:
        vehicle_id = msg.get_srcSystem()
        if 1 <= vehicle_id <= 5:
            # Check if custom mode is enabled before using custom_mode
            if msg.base_mode & mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED:
                self.vehicle_modes[vehicle_id] = msg.custom_mode
            else:
                self.vehicle_modes[vehicle_id] = None
            
            # Check SAFETY_ARMED flag in base_mode (bit 7 / 0x80 / 128)
            self.vehicle_armed[vehicle_id] = bool(msg.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED)
            
            # Store system_status (MAV_STATE enum)
            self.vehicle_system_status[vehicle_id] = msg.system_status
            
            self.last_heartbeat[vehicle_id] = time.time()
```

**Key Points:**
1. **CUSTOM_MODE_ENABLED check** - Validates `custom_mode` is meaningful
2. **SAFETY_ARMED bitwise AND** - Correctly extracts armed status from bit 7
3. **system_status tracking** - Monitors vehicle state (BOOT, STANDBY, ACTIVE, etc.)

#### ✅ Added Helper Functions
```python
def get_mode_name(self, mode_num: int) -> str:
    """Get ArduPlane mode name from custom_mode number"""
    mode_map = {
        0: "MANUAL", 1: "CIRCLE", 2: "STABILIZE", 3: "TRAINING",
        4: "ACRO", 5: "FBWA", 6: "FBWB", 7: "CRUISE", 8: "AUTOTUNE",
        10: "AUTO", 11: "RTL", 12: "LOITER", 13: "TAKEOFF",
        14: "AVOID_ADSB", 15: "GUIDED", ...
    }
    return mode_map.get(mode_num, f"UNKNOWN({mode_num})")

def get_system_status_name(self, status_num: int) -> str:
    """Get MAV_STATE name from system_status number"""
    status_map = {
        0: "UNINIT", 1: "BOOT", 2: "CALIBRATING", 3: "STANDBY",
        4: "ACTIVE", 5: "CRITICAL", 6: "EMERGENCY", ...
    }
    return status_map.get(status_num, f"UNKNOWN({status_num})")
```

#### ✅ Enhanced Status Reporting
```python
def get_vehicle_status(self, vehicle_id: int) -> dict:
    """Get current status of a vehicle from heartbeat"""
    self.update_heartbeats(0.5)
    mode_num = self.vehicle_modes.get(vehicle_id, None)
    return {
        'mode': mode_num,
        'mode_name': self.get_mode_name(mode_num) if mode_num is not None else "UNKNOWN",
        'armed': self.vehicle_armed.get(vehicle_id, False),
        'system_status': self.vehicle_system_status.get(vehicle_id, 0),
        'system_status_name': self.get_system_status_name(self.vehicle_system_status.get(vehicle_id, 0)),
        'heartbeat_age': time.time() - self.last_heartbeat.get(vehicle_id, 0)
    }
```

### In `simple_logger.py`

#### ✅ Proper HEARTBEAT Parsing
```python
elif msg_type == 'HEARTBEAT':
    # Check if custom mode is enabled before using custom_mode
    mode_value = msg.custom_mode if (msg.base_mode & mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED) else 0
    
    # Check SAFETY_ARMED flag in base_mode
    armed_status = bool(msg.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED)
    
    self.update_vehicle_state(vehicle_id, {
        'mode': mode_value,
        'armed': armed_status
    })
```

**Key Points:**
1. Validates `custom_mode` is enabled before using it
2. Correctly extracts armed status from `base_mode` bit 7
3. Logs proper values to CSV

## Example Output (Before vs After)

### Before (WRONG ❌):
```
--- Vehicle 1 ---
  Status: Mode=13, Armed=False
  🔧 Arming Vehicle 1...
  ✅ Vehicle 1: ARMED confirmed
```
- No validation if custom_mode was actually enabled
- No system state information
- Less informative

### After (CORRECT ✅):
```
--- Vehicle 1 ---
  Status: Mode=TAKEOFF (13), Armed=False, State=STANDBY
  🔧 Arming Vehicle 1...
  ✅ Vehicle 1: ARMED (State: ACTIVE)
  🛫 Vehicle 1 beginning takeoff
```
- Validates custom_mode flag before use
- Shows human-readable mode name
- Shows system state (STANDBY → ACTIVE when armed)
- Much more informative!

## CSV Log Output

### Before (Potentially incorrect):
```csv
timestamp,time_boot_ms,vehicle_id,mode,armed,...
1760079018.866,75024,2,13,0,...  ← mode might be invalid if flag not set
```

### After (Correctly validated):
```csv
timestamp,time_boot_ms,vehicle_id,mode,armed,...
1760079018.866,75024,2,13,0,...  ← mode is 0 if CUSTOM_MODE_ENABLED flag not set
1760079018.866,75024,2,13,1,...  ← armed=1 only if SAFETY_ARMED flag (bit 7) is set
```

## Why This Matters

### 1. **Prevents Invalid Data**
- Won't use `custom_mode` when it's undefined
- Won't misinterpret armed status

### 2. **Proper State Machine Tracking**
```
UNINIT → BOOT → CALIBRATING → STANDBY → (ARM) → ACTIVE
```
- Can now track the complete vehicle state lifecycle
- Useful for debugging initialization and arming issues

### 3. **Better Diagnostics**
- See exact state when commands fail
- Understand why arming might be rejected (e.g., still in BOOT state)

### 4. **Follows MAVLink Spec**
- Correctly implements the HEARTBEAT message handling
- Won't break with different autopilots or configurations

## Testing the Fix

Run your simulation and watch for the improved output:
```bash
python3 run_sitl_test.py
```

You should now see:
```
PHASE 2: ARM vehicles (they will takeoff immediately)
============================================================

--- Vehicle 1 ---
  Status: Mode=TAKEOFF (13), Armed=False, State=STANDBY
  🔧 Arming Vehicle 1...
  ✅ Vehicle 1: ARMED (State: ACTIVE)
  🛫 Vehicle 1 beginning takeoff
```

## Technical Details

### Bitwise Operations Explained
```python
base_mode = 129  # Binary: 10000001
                 #         ↑      ↑
                 #         |      └── CUSTOM_MODE_ENABLED (bit 0)
                 #         └───────── SAFETY_ARMED (bit 7)

# Check CUSTOM_MODE_ENABLED
if base_mode & 0x01:  # 129 & 1 = 1 (TRUE)
    use_custom_mode = True

# Check SAFETY_ARMED  
if base_mode & 0x80:  # 129 & 128 = 128 (TRUE)
    armed = True
```

### Why `bool()` Is Important
```python
# Without bool():
armed = msg.base_mode & MAV_MODE_FLAG_SAFETY_ARMED  # Returns 128 or 0

# With bool():
armed = bool(msg.base_mode & MAV_MODE_FLAG_SAFETY_ARMED)  # Returns True or False
```

## Summary

✅ **Fixed base_mode flag checking** - Validates CUSTOM_MODE_ENABLED before using custom_mode  
✅ **Fixed armed status** - Correctly checks SAFETY_ARMED bit (bit 7) in base_mode  
✅ **Added system_status tracking** - Monitors MAV_STATE (UNINIT, BOOT, STANDBY, ACTIVE, etc.)  
✅ **Added helper functions** - Human-readable mode and state names  
✅ **Enhanced logging** - Better diagnostics and status reporting  
✅ **Follows MAVLink spec** - Proper HEARTBEAT message handling  

Now the commander and logger correctly interpret the HEARTBEAT message according to MAVLink protocol! 🚁✨

