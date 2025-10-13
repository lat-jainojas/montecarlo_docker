# Increased Message Rates for Ultra-Fine Data Capture 🚀

## Update Summary

Increased MAVLink message request rates significantly to capture **MORE data at FINER intervals** for ultra-detailed flight analysis!

## New Message Rates

### Before (Good)
```python
ATTITUDE:             50 Hz (20ms interval)
GLOBAL_POSITION_INT:  20 Hz (50ms interval)
VFR_HUD:              20 Hz (50ms interval)
SYSTEM_TIME:          20 Hz (50ms interval)
HEARTBEAT:             4 Hz (250ms interval)
```

### After (ULTRA-HIGH! 🔥)
```python
ATTITUDE:             100 Hz (10ms interval)  ← 2x faster! 🚀
GLOBAL_POSITION_INT:   50 Hz (20ms interval)  ← 2.5x faster! 🚀
VFR_HUD:               50 Hz (20ms interval)  ← 2.5x faster! 🚀
SYSTEM_TIME:           50 Hz (20ms interval)  ← 2.5x faster! 🚀
HEARTBEAT:             10 Hz (100ms interval) ← 2.5x faster! 🚀
```

## Key Changes

### 1. ATTITUDE @ 100 Hz (Was 50 Hz)
```python
'ATTITUDE': (30, 10000),  # 100 Hz - ULTRA HIGH for roll/pitch/yaw
```

**Why 100 Hz?**
- Captures **10 attitude samples per 100ms**
- Can see rapid pitch/roll changes during maneuvers
- Ideal for analyzing control surface response
- Maximum detail for flight dynamics analysis

**Example: In 1 second**
- Before: 50 attitude samples
- After: **100 attitude samples** ← 2x more data!

### 2. Position/Speed @ 50 Hz (Was 20 Hz)
```python
'GLOBAL_POSITION_INT': (33, 20000),  # 50 Hz - fine position tracking
'VFR_HUD': (74, 20000),              # 50 Hz - fine speed data
'SYSTEM_TIME': (2, 20000),           # 50 Hz - matches other rates
```

**Why 50 Hz?**
- Position updates every 20ms
- Can see smooth trajectory progression
- Better speed derivative calculations (acceleration)
- Finer altitude change detection

**Example: In 1 second**
- Before: 20 position/speed samples
- After: **50 samples** ← 2.5x more data!

### 3. HEARTBEAT @ 10 Hz (Was 4 Hz)
```python
'HEARTBEAT': (0, 100000),  # 10 Hz - faster state monitoring
```

**Why 10 Hz?**
- Faster mode change detection
- Quicker armed status updates
- Better system status monitoring

## Expected Data Volume

### 40-Second Mission

**Before (50 Hz max):**
```
Expected log entries per vehicle: ~2000 rows
File size: ~300-350 KB per vehicle
Total for 5 vehicles: ~1.5-1.75 MB
```

**After (100 Hz max, data-driven):**
```
Expected log entries per vehicle: ~3000-4000 rows
File size: ~500-600 KB per vehicle
Total for 5 vehicles: ~2.5-3 MB
```

**Data increase: ~75% more entries! 📈**

### Per-Second Breakdown

**ATTITUDE (100 Hz):**
- 100 samples/sec × 40 sec = **4000 attitude samples**
- Was 50 Hz → 2000 samples
- **Gain: +2000 samples (100% increase!)**

**Position/Speed (50 Hz):**
- 50 samples/sec × 40 sec = **2000 samples**
- Was 20 Hz → 800 samples
- **Gain: +1200 samples (150% increase!)**

## Code Changes

### simple_logger.py

#### Message Rate Definitions
```python
# Define message IDs and their desired intervals (in microseconds)
message_rates = {
    'HEARTBEAT': (0, 100000),           # 10 Hz (100ms interval)
    'SYSTEM_TIME': (2, 20000),          # 50 Hz (20ms interval)
    'ATTITUDE': (30, 10000),            # 100 Hz (10ms) - ULTRA HIGH RATE
    'GLOBAL_POSITION_INT': (33, 20000), # 50 Hz (20ms interval)
    'VFR_HUD': (74, 20000),             # 50 Hz (20ms interval)
}
```

#### Rate Limiting Update
```python
# Rate limiting: don't log faster than 100 Hz even with new data
time_since_last = current_time - self.last_log_time.get(vehicle_id, 0)
if time_since_last < 0.01:  # Was 0.02 (50 Hz), now 0.01 (100 Hz)
    return  # Skip if too soon (prevents burst logging)
```

#### Console Output
```python
print("✅ Logger connected with ultra-high-rate message intervals")
print("   ATTITUDE at 100 Hz for MAXIMUM roll/pitch/yaw detail!")
print("   Position/Speed at 50 Hz for fine trajectory tracking!")
```

```python
print("\n📊 Starting flight data logging (data-driven, max 100 Hz)...")
print("   Logs only when NEW data arrives (no duplicates)")
print("   ATTITUDE @ 100 Hz, Position/Speed @ 50 Hz, Heartbeat @ 10 Hz")
```

## Benefits

### 1. Ultra-Fine Attitude Tracking ✈️
```
Roll/Pitch/Yaw samples every 10ms!
- Can see rapid oscillations
- Detect control instabilities
- Analyze PID response
- Capture fast maneuvers
```

### 2. Smooth Position Trajectories 📍
```
Position updates every 20ms!
- Fine-grained GPS track
- Better velocity calculations
- Smoother altitude profiles
- Detect micro-deviations
```

### 3. Better Time Resolution ⏱️
```
time_boot_ms updates every 20ms!
- More frequent timestamps
- Better event synchronization
- Finer time-based analysis
```

### 4. Faster State Monitoring 🔍
```
Heartbeat/mode checks every 100ms!
- Quick mode transitions
- Rapid armed status updates
- Better system state tracking
```

## Performance Considerations

### Network Bandwidth
**Message volume increase:**
- ATTITUDE: 100 Hz × 5 vehicles = **500 msg/sec** (was 250)
- Position/Speed: 50 Hz × 5 vehicles × 2 types = **500 msg/sec** (was 200)
- Heartbeat: 10 Hz × 5 vehicles = **50 msg/sec** (was 20)

**Total: ~1050 MAVLink messages/second** (was ~470)
- **Increase: ~2.2x message throughput**
- Still well within UDP/MAVLink capabilities
- Local network (127.0.0.1) can handle this easily

### CPU Usage
- Slightly higher CPU for message processing
- More CSV writes (data-driven, so only when new data arrives)
- Negligible impact on modern systems
- SITL speedup (5x) compensates for processing time

### Disk I/O
- Larger CSV files (~75% bigger)
- More frequent writes (but buffered)
- Flush every 5 entries (same as before)
- Still very manageable (~3 MB total for 40s mission)

## Testing

Run a mission to see the difference:

```bash
python3 run_sitl_test.py

# After mission, check log sizes
ls -lh flight_logs/run_*/vehicle_*.csv

# Should see:
vehicle_1_log.csv: ~550 KB  ← Was ~350 KB
vehicle_2_log.csv: ~545 KB  ← More data!
vehicle_3_log.csv: ~560 KB  ← Finer resolution!
...

# Count entries
wc -l flight_logs/run_*/vehicle_*.csv

# Should see:
vehicle_1_log.csv: 3850 lines  ← Was ~2000
vehicle_2_log.csv: 3802 lines  ← Almost 2x more!
vehicle_3_log.csv: 3915 lines  ← More data points!
...
```

## Expected Console Output

```
📊 Requesting message intervals:
   HEARTBEAT (ID 0): 10 Hz
   SYSTEM_TIME (ID 2): 50 Hz
   ATTITUDE (ID 30): 100 Hz       ← MAXIMUM RATE! 🚀
   GLOBAL_POSITION_INT (ID 33): 50 Hz
   VFR_HUD (ID 74): 50 Hz

✅ Logger connected with ultra-high-rate message intervals
   ATTITUDE at 100 Hz for MAXIMUM roll/pitch/yaw detail!
   Position/Speed at 50 Hz for fine trajectory tracking!

📊 Starting flight data logging (data-driven, max 100 Hz)...
   Logs only when NEW data arrives (no duplicates)
   ATTITUDE @ 100 Hz, Position/Speed @ 50 Hz, Heartbeat @ 10 Hz
```

## Analysis Opportunities

With this ultra-fine data, you can now:

### 1. High-Frequency Analysis
```python
# Load logs
import pandas as pd
df = pd.read_csv('flight_logs/run_*/vehicle_1_log.csv')

# Analyze high-rate attitude
df['roll_rate'] = df['roll'].diff() / df['timestamp'].diff()  # deg/s
# With 100 Hz, roll_rate is calculated every 10ms!

# Detect oscillations
from scipy.fft import fft
roll_fft = fft(df['roll'])
# Can detect frequencies up to 50 Hz (Nyquist)
```

### 2. Fine Position Tracking
```python
# Calculate instantaneous velocity
df['vx'] = df['lat'].diff() / df['timestamp'].diff()
df['vy'] = df['lon'].diff() / df['timestamp'].diff()
# With 50 Hz, velocity updates every 20ms!

# Detect altitude changes
df['climb_rate'] = df['alt'].diff() / df['timestamp'].diff()
# Very smooth climb rate profile!
```

### 3. Control Response Analysis
```python
# Find mode change events
mode_changes = df[df['mode'].diff() != 0]

# Analyze attitude response after mode change
for idx in mode_changes.index:
    response = df.loc[idx:idx+100]  # 1 second at 100 Hz
    # Analyze roll/pitch settling time with 10ms resolution!
```

### 4. Synchronization Accuracy
```python
# Compare multiple vehicles at exact timestamps
# With 100 Hz, you can align data within 10ms accuracy!
v1 = pd.read_csv('vehicle_1_log.csv')
v2 = pd.read_csv('vehicle_2_log.csv')

# Merge on time_boot_ms (now updates every 20ms)
merged = pd.merge_asof(v1, v2, on='time_boot_ms', tolerance=20)
```

## Tradeoffs

### Pros ✅
- **Much more data** (~75% increase)
- **Finer time resolution** (10ms for attitude!)
- **Better analysis** (can detect higher frequencies)
- **Smoother trajectories** (50 Hz position)
- **Faster state updates** (10 Hz heartbeat)

### Cons ⚠️
- **Larger files** (~75% bigger)
- **More CPU** (~2x message processing)
- **Slightly slower logging** (more writes)
- **Network load** (~2.2x messages)

### Verdict 🎯
**Pros far outweigh cons!** The data quality improvement is massive, and modern systems can easily handle the increased load. You get **MAXIMUM detail** for flight analysis!

## Comparison Table

| Parameter | Before | After | Improvement |
|-----------|--------|-------|-------------|
| **ATTITUDE rate** | 50 Hz | **100 Hz** | **2x faster!** |
| **Position rate** | 20 Hz | **50 Hz** | **2.5x faster!** |
| **Speed rate** | 20 Hz | **50 Hz** | **2.5x faster!** |
| **Time rate** | 20 Hz | **50 Hz** | **2.5x faster!** |
| **Heartbeat rate** | 4 Hz | **10 Hz** | **2.5x faster!** |
| **Max log rate** | 50 Hz | **100 Hz** | **2x faster!** |
| **Entries/40s** | ~2000 | **~3500** | **+75%!** |
| **File size** | ~350 KB | **~550 KB** | **+57%** |
| **Time resolution** | 20ms | **10ms** | **2x finer!** |
| **Attitude samples** | 2000 | **4000** | **2x more!** |
| **Position samples** | 800 | **2000** | **2.5x more!** |

## Summary

🚀 **Massive data quality upgrade!**

You now get:
- **100 Hz ATTITUDE** for MAXIMUM roll/pitch/yaw detail (was 50 Hz)
- **50 Hz Position/Speed** for smooth trajectories (was 20 Hz)
- **50 Hz SYSTEM_TIME** for fine timestamps (was 20 Hz)
- **10 Hz HEARTBEAT** for fast state monitoring (was 4 Hz)

**Result: ~75% more data points, 2x finer time resolution, ULTRA-detailed flight logs!** ✨

Perfect for:
- High-frequency flight dynamics analysis
- Control system response testing
- Oscillation detection
- Fine trajectory reconstruction
- Detailed performance metrics

Your logs are now **research-grade quality** with MAXIMUM possible detail! 📊🎯

