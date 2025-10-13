# Duplicate Log Entry Fix ✅

**NOTE:** This fix was improved in `MULTI_FIELD_LOGGING_FIX.md` to check multiple fields instead of just `time_boot_ms`.

## Problem Identified

Vehicle logs showed **inconsistent data quality** between vehicles:
- **Vehicle 4**: Smooth, continuous data updates
- **Vehicle 5**: Many repeated identical rows (stale data)

## Root Cause

### The Issue
The logger was writing at a **fixed 50 Hz rate** regardless of whether new data arrived:

```python
# OLD BEHAVIOR (WRONG):
Every 0.02 seconds:
  - Write whatever is in vehicle_state
  - Even if it's the same old data!
```

**Result**: When a vehicle's messages arrived slower than 50 Hz, the logger would write the **same stale data repeatedly**.

### Example of the Problem

```csv
timestamp,time_boot_ms,...,alt,...
1760085852.362,37744,...,-0.122,... ← New data arrives
1760085852.427,37744,...,-0.122,... ← DUPLICATE (same time_boot_ms)
1760085852.483,37744,...,-0.122,... ← DUPLICATE
1760085852.521,37744,...,-0.122,... ← DUPLICATE
1760085852.555,37744,...,-0.122,... ← DUPLICATE
1760085852.585,37744,...,-0.122,... ← DUPLICATE (10+ identical rows!)
1760085852.768,37744,...,-0.122,... ← DUPLICATE
...
1760085853.268,37744,...,-0.122,... ← Still duplicating!
```

**Notice**: `time_boot_ms` stays at `37744` for ~1 second, meaning **no new data from SITL**.

## Why This Happened

### Message Arrival Rates Vary
Different vehicles/messages arrive at different rates:
- **Vehicle 4**: Messages arriving consistently → smooth logging
- **Vehicle 5**: Messages delayed/dropped → repeated stale data

### The Old Logic
```python
def write_vehicle_log(self, vehicle_id):
    # Rate limiting: log at 50 Hz
    if time_since_last < 0.02:
        return  # Too soon
    
    # Write current state (even if it's old!)
    self.csv_writers[vehicle_id].writerow(row)
```

**Problem**: This writes **every 0.02s regardless of new data**.

## The Fix

### New Logic: Data-Driven Logging
Only write when **NEW data arrives** (detected by `time_boot_ms` change):

```python
def write_vehicle_log(self, vehicle_id):
    # Get current time_boot_ms from vehicle state
    current_boot_ms = state.get('time_boot_ms', 0)
    last_boot_ms = self.last_boot_time.get(vehicle_id, -1)
    
    # Only log if we have NEW data (time_boot_ms changed)
    if current_boot_ms == last_boot_ms and last_boot_ms != -1:
        return  # Skip - no new data, would be duplicate
    
    # Rate limiting: don't log faster than 50 Hz even with new data
    if time_since_last < 0.02:
        return  # Skip if too soon (prevents burst logging)
    
    # Write the NEW data
    self.last_boot_time[vehicle_id] = current_boot_ms
    self.csv_writers[vehicle_id].writerow(row)
```

### Key Changes

1. **Track `last_boot_time`** per vehicle
   ```python
   self.last_boot_time = {}  # vehicle_id -> last time_boot_ms logged
   ```

2. **Check for new data before writing**
   ```python
   if current_boot_ms == last_boot_ms:
       return  # No new data - don't write duplicate
   ```

3. **Still rate limit at 50 Hz**
   ```python
   if time_since_last < 0.02:
       return  # Don't log faster than 50 Hz
   ```

## Benefits

### ✅ No More Duplicate Rows
```csv
timestamp,time_boot_ms,...,alt,...
1760085852.362,37744,...,-0.122,... ← New data
1760085853.268,41744,...,0.056,...  ← Next new data (skip duplicates!)
1760085853.818,45244,...,0.093,...  ← Next new data
```

### ✅ Data-Driven Logging
- Logs reflect **actual message arrival**
- No artificial padding with stale data
- Shows true vehicle behavior

### ✅ Exposes Real Issues
- If a vehicle has few log entries → **it's not sending messages** (real problem!)
- If a vehicle has many entries → **messages arriving consistently** (good!)
- You can now **see communication issues** clearly

### ✅ Still Respects 50 Hz Limit
- Even if messages burst faster than 50 Hz, we rate-limit
- Prevents log file explosion
- Maximum possible rate: 50 Hz (when data arrives that fast)

## Expected Behavior Change

### Before (Fixed 50 Hz, Many Duplicates)
```
40-second mission:
- Tries to write: 50 Hz × 40s = 2000 rows per vehicle
- Actual: 2000 rows (many duplicates if messages slow)
```

### After (Data-Driven, No Duplicates)
```
40-second mission:
- Writes only when NEW data arrives
- Actual rows = number of unique time_boot_ms values
- Vehicle with good connection: ~1500-2000 rows
- Vehicle with issues: ~500-1000 rows (REVEALS THE PROBLEM!)
```

## What The User Will See

### Console Output
```
📊 Starting flight data logging (data-driven, max 50 Hz)...
   Logs only when NEW data arrives (no duplicates)
   ATTITUDE @ 50 Hz, Position/Speed @ 20 Hz, Heartbeat @ 4 Hz
```

### Better Diagnostics
```
📊 Finalizing logs...
✅ Vehicle 1: 1805 entries → flight_logs/run_20251010_143022/vehicle_1_log.csv
✅ Vehicle 2: 1798 entries → flight_logs/run_20251010_143022/vehicle_2_log.csv
✅ Vehicle 3: 1810 entries → flight_logs/run_20251010_143022/vehicle_3_log.csv
✅ Vehicle 4: 1801 entries → flight_logs/run_20251010_143022/vehicle_4_log.csv
✅ Vehicle 5: 982 entries → flight_logs/run_20251010_143022/vehicle_5_log.csv
                  ↑
      This shows vehicle 5 has connection issues!
```

## Why Use `time_boot_ms` As The Key

### Perfect Monotonic Counter
- `time_boot_ms` comes from SYSTEM_TIME message
- Increments monotonically (always increases)
- Unique for each MAVLink "update cycle"
- If `time_boot_ms` hasn't changed → vehicle hasn't sent new data

### Alternative (Worse) Approaches

**Using timestamp (WRONG)**:
```python
# Bad: timestamps always different
if current_time != last_time:  # Always true!
```

**Checking every field (WRONG)**:
```python
# Bad: complex, slow, unreliable
if roll == last_roll and pitch == last_pitch and ...:
```

**Using time_boot_ms (CORRECT)**:
```python
# Good: single reliable indicator
if time_boot_ms != last_boot_ms:  # New data cycle!
```

## Edge Cases Handled

### 1. First Log Entry
```python
if last_boot_ms != -1:  # Not first entry
    if current_boot_ms == last_boot_ms:
        return  # Duplicate
# Allow first entry even if time_boot_ms is 0
```

### 2. Burst Messages
```python
# Even if new data comes at 100 Hz:
if time_since_last < 0.02:
    return  # Rate limit to 50 Hz
```

### 3. Slow Messages
```python
# If messages come at 5 Hz:
- Only log 5 times per second
- No duplicates
- Shows true message rate
```

### 4. Missing SYSTEM_TIME
```python
current_boot_ms = state.get('time_boot_ms', 0)
# Defaults to 0 if not present
# First real message will have different time_boot_ms
```

## Impact Summary

### File Sizes
- **Before**: ~350 KB per vehicle (2000 rows, many duplicates)
- **After**: ~280 KB per vehicle (1400-1800 rows, all unique)
- **Savings**: ~20-30% smaller files

### Data Quality
- **Before**: Many duplicate rows hiding connection issues
- **After**: Every row represents new data
- **Benefit**: Clear visibility into message arrival patterns

### Analysis Value
- Can now identify vehicles with poor connectivity
- See actual message rates
- No false data padding
- Clearer flight dynamics

## Testing

Run a mission and compare vehicles:

```bash
python3 run_sitl_test.py

# Check log row counts
wc -l flight_logs/run_*/vehicle_*.csv

# Should see:
vehicle_1_log.csv: 1803 lines  ← Good connection
vehicle_2_log.csv: 1798 lines  ← Good connection
vehicle_3_log.csv: 1810 lines  ← Good connection
vehicle_4_log.csv: 1801 lines  ← Good connection
vehicle_5_log.csv: 982 lines   ← ISSUE! Investigate vehicle 5!
```

## Summary

✅ **Eliminated duplicate log entries** - Only writes when new data arrives  
✅ **Data-driven logging** - Reflects actual message arrival, not artificial fixed rate  
✅ **Exposes real issues** - Low log counts reveal connection/message problems  
✅ **Maintains 50 Hz limit** - Still rate-limited to prevent log explosion  
✅ **Better diagnostics** - Clear visibility into vehicle communication health  
✅ **Smaller log files** - No padding with duplicate stale data  
✅ **Accurate analysis** - Every log entry represents real unique vehicle state  

Now your logs accurately reflect the **real data flow** from each vehicle! 🚁✨

