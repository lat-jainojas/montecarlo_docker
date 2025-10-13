# Ultra-Fine Logging with MAV_CMD_SET_MESSAGE_INTERVAL ✅

## What Changed

Switched from the **old** `request_data_stream_send` to the **modern** `MAV_CMD_SET_MESSAGE_INTERVAL` for precise per-message rate control.

## Why This Is Better

### Old Method (REQUEST_DATA_STREAM)
```python
# ONE rate for ALL messages in a stream
mav.request_data_stream_send(
    vehicle_id, 1,
    MAV_DATA_STREAM_ALL,
    20,  # 20 Hz for EVERYTHING
    1
)
```

❌ **Problems:**
- All messages in the stream get the same rate
- No control over individual messages
- Less efficient (getting data you don't need at high rate)
- **Deprecated** in favor of SET_MESSAGE_INTERVAL

### New Method (MAV_CMD_SET_MESSAGE_INTERVAL)
```python
# INDIVIDUAL rate for EACH message
mav.command_long_send(
    vehicle_id, 1,
    MAV_CMD_SET_MESSAGE_INTERVAL,
    0,
    msg_id,      # Which message (e.g., ATTITUDE = 30)
    interval_us, # Interval in microseconds
    0, 0, 0, 0, 0
)
```

✅ **Benefits:**
- Precise control per message type
- Request high rates ONLY for what you need
- More efficient bandwidth usage
- Modern MAVLink approach

## Message Rates Configured

| Message | ID | Rate | Interval | Purpose |
|---------|----|----- |----------|---------|
| **ATTITUDE** | 30 | **50 Hz** | 20,000 µs | **Ultra-fine roll/pitch/yaw tracking** |
| GLOBAL_POSITION_INT | 33 | 20 Hz | 50,000 µs | Position (lat/lon/alt) |
| VFR_HUD | 74 | 20 Hz | 50,000 µs | Airspeed, groundspeed |
| SYSTEM_TIME | 2 | 20 Hz | 50,000 µs | Boot time tracking |
| HEARTBEAT | 0 | 4 Hz | 250,000 µs | Mode & armed status |

### Why These Rates?

#### ATTITUDE @ 50 Hz (20ms) - **HIGHEST RATE**
```
Roll/Pitch/Yaw changes during flight maneuvers happen FAST!
- Takeoff: rapid pitch up
- Turns: roll rate changes
- Turbulence: quick corrections

50 Hz captures these dynamics in FINE DETAIL:
- 20ms between samples
- Can see sub-second attitude changes
- Perfect for control analysis
```

#### Position/Speed @ 20 Hz (50ms)
```
Position and velocity change more slowly than attitude
- 20 Hz is sufficient for trajectory analysis
- GPS updates typically 5-10 Hz anyway
- Balances detail with efficiency
```

#### Heartbeat @ 4 Hz (250ms)
```
Mode and armed status don't change rapidly
- 4 Hz is plenty to catch state changes
- Reduces unnecessary traffic
- Still responsive (250ms max delay)
```

## Impact on Logging

### CSV Write Rate: 50 Hz
```python
# Rate limiting: log at 50 Hz (0.02 second intervals)
if time_since_last < 0.02:
    return  # Skip if too soon
```

**Matches the HIGHEST message rate (ATTITUDE @ 50 Hz)**

### Data Volume

| Metric | 10 Hz | 20 Hz | **50 Hz** | Change |
|--------|-------|-------|-----------|--------|
| **Interval** | 100ms | 50ms | **20ms** | **5x faster** |
| **Rows/40s** | 400 | 800 | **2000** | **5x more** |
| **File size** | ~70 KB | ~140 KB | **~350 KB** | Still small! |

**For 5 vehicles:** ~1.75 MB per 40-second mission

### What You Get

```csv
timestamp,time_boot_ms,vehicle_id,mode,armed,lat,lon,alt,roll,pitch,yaw,airspeed,groundspeed
1760079055.000,260285,2,13,1,-35.363,149.165,0.147,0.069,-0.048,-6.408,8.473,11.997
1760079055.020,260305,2,13,1,-35.363,149.165,0.155,0.071,-0.051,-6.410,8.485,12.012
1760079055.040,260325,2,13,1,-35.363,149.165,0.162,0.072,-0.055,-6.415,8.499,12.028
                 ↑
              20ms intervals - captures EVERY attitude change!
```

## Code Implementation

### Before (Old Method)
```python
def connect(self):
    # Wait for connection
    time.sleep(2)
    
    # Request ALL messages at 20 Hz
    for vehicle_id in range(1, 6):
        self.mav.mav.request_data_stream_send(
            vehicle_id, 1,
            mavutil.mavlink.MAV_DATA_STREAM_ALL,
            20,  # Everything at 20 Hz
            1
        )
```

### After (New Method)
```python
def connect(self):
    # Wait for connection
    time.sleep(2)
    
    # Define per-message rates (microseconds)
    message_rates = {
        'HEARTBEAT': (0, 250000),           # 4 Hz
        'SYSTEM_TIME': (2, 50000),          # 20 Hz
        'ATTITUDE': (30, 20000),            # 50 Hz ← HIGH RATE!
        'GLOBAL_POSITION_INT': (33, 50000), # 20 Hz
        'VFR_HUD': (74, 50000),             # 20 Hz
    }
    
    # Set each message interval individually
    for vehicle_id in range(1, 6):
        for msg_name, (msg_id, interval_us) in message_rates.items():
            self.mav.mav.command_long_send(
                vehicle_id, 1,
                mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL,
                0,
                msg_id,      # param1: Message ID
                interval_us, # param2: Interval in microseconds
                0, 0, 0, 0, 0
            )
            time.sleep(0.01)  # Small delay between commands
```

## MAVLink Message IDs

```python
# Common message IDs for ArduPilot
HEARTBEAT = 0
SYSTEM_TIME = 2
ATTITUDE = 30
GLOBAL_POSITION_INT = 33
VFR_HUD = 74

# Others you might want:
# GPS_RAW_INT = 24
# SCALED_PRESSURE = 29
# RC_CHANNELS = 65
# SERVO_OUTPUT_RAW = 36
# BATTERY_STATUS = 147
```

## Expected Console Output

```
📊 Logger initialized, output: flight_logs/run_20251010_143022

🔌 Logger connecting to udp:127.0.0.1:14550...

📊 Requesting message intervals:
   HEARTBEAT (ID 0): 4 Hz
   SYSTEM_TIME (ID 2): 20 Hz
   ATTITUDE (ID 30): 50 Hz
   GLOBAL_POSITION_INT (ID 33): 20 Hz
   VFR_HUD (ID 74): 20 Hz

✅ Logger connected with high-rate message intervals
   ATTITUDE at 50 Hz for finest roll/pitch/yaw data!

📊 Starting flight data logging at 50 Hz...
   Listening for high-rate ATTITUDE messages (50 Hz)...
   Listening for position/speed messages (20 Hz)...
```

## Advantages for Analysis

### 1. **Capture Fast Dynamics**
```python
# With 50 Hz ATTITUDE data, you can analyze:
- Roll rate during turns: d(roll)/dt every 20ms
- Pitch changes during takeoff: high temporal resolution
- Control loop response: see oscillations and damping
- Turbulence effects: catch rapid disturbances
```

### 2. **Efficient Bandwidth**
```python
# Only high-rate where needed:
- ATTITUDE: 50 Hz = 50 msg/s × 32 bytes = 1.6 KB/s per vehicle
- Position: 20 Hz = 20 msg/s × 28 bytes = 0.56 KB/s per vehicle
- Heartbeat: 4 Hz = 4 msg/s × 9 bytes = 0.036 KB/s per vehicle

Total: ~2.2 KB/s per vehicle = 11 KB/s for 5 vehicles
Very manageable!
```

### 3. **Better Than Fixed Rate**
```python
# Old way: Everything at 20 Hz
- Position at 20 Hz: OK
- Attitude at 20 Hz: TOO SLOW (misses dynamics)
- Heartbeat at 20 Hz: WASTEFUL (changes rarely)

# New way: Optimized per message
- Position at 20 Hz: Perfect
- Attitude at 50 Hz: Captures all dynamics
- Heartbeat at 4 Hz: Sufficient, saves bandwidth
```

## Adjusting Rates

To change rates, edit the `message_rates` dictionary:

```python
message_rates = {
    'ATTITUDE': (30, 10000),  # 100 Hz for MAXIMUM detail!
    # interval_us = 1,000,000 / desired_Hz
    # 100 Hz = 1,000,000 / 100 = 10,000 µs
}
```

### Rate Examples:
| Hz | Interval (µs) | Use Case |
|----|---------------|----------|
| 4 | 250,000 | Slow-changing data (heartbeat) |
| 10 | 100,000 | Standard rate |
| 20 | 50,000 | Medium-high rate |
| 50 | 20,000 | High rate (current ATTITUDE) |
| 100 | 10,000 | Very high rate (max detail) |
| 200 | 5,000 | Ultra-high rate (if supported) |

## Comparison Summary

| Feature | REQUEST_DATA_STREAM | MAV_CMD_SET_MESSAGE_INTERVAL |
|---------|---------------------|------------------------------|
| **Control** | Stream-level (groups) | Per-message (individual) |
| **Efficiency** | Low (all or nothing) | High (optimize each) |
| **Status** | Deprecated | Modern, recommended |
| **Flexibility** | Limited | Full control |
| **Bandwidth** | Higher | Lower (optimized) |
| **Detail** | Fixed rate for all | Variable rates |

## Testing

Run a mission and check the results:

```bash
# Run the test
python3 run_sitl_test.py

# Check log file size and row count
wc -l flight_logs/run_*/vehicle_1_log.csv
# Should show ~2000 lines (1 header + ~2000 data rows)

# Verify time intervals
python3 -c "
import pandas as pd
df = pd.read_csv('flight_logs/run_20251010_143022/vehicle_1_log.csv')
df['time_diff'] = df['timestamp'].diff()
print('Average interval:', df['time_diff'].mean())
print('Min interval:', df['time_diff'].min())
print('Max interval:', df['time_diff'].max())
print('Expected: 0.02s (50 Hz)')
"
```

## Summary

✅ **Switched to MAV_CMD_SET_MESSAGE_INTERVAL** - Modern, precise message control  
✅ **ATTITUDE @ 50 Hz** - Ultra-fine roll/pitch/yaw tracking (20ms intervals)  
✅ **Position/Speed @ 20 Hz** - Sufficient rate for trajectory analysis  
✅ **Heartbeat @ 4 Hz** - Efficient state monitoring  
✅ **~2000 log entries** per 40-second mission (5x more than original 10 Hz)  
✅ **Optimized bandwidth** - High rates only where needed  
✅ **Better dynamics capture** - See rapid attitude changes during maneuvers  
✅ **Perfect for analysis** - Control systems, Monte Carlo, flight testing  

Now you have the **finest possible flight data** for detailed analysis! 🚁✨

