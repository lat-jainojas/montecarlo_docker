#!/usr/bin/env python3
"""
Simple Flight Logger - Logs all vehicle data to CSV at high rate
"""

import time
import csv
import math
from pathlib import Path
from pymavlink import mavutil


class SimpleLogger:
    def __init__(self, vehicle_ports: dict = None, output_dir: str = "flight_logs"):
        """
        Initialize logger with separate connections per vehicle
        
        Args:
            vehicle_ports: Dict mapping vehicle_id -> UDP port (e.g., {1: 14551, 2: 14561, ...})
            output_dir: Directory to store log files
        """
        # Create timestamped subfolder for this run
        from datetime import datetime
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        self.output_dir = Path(output_dir) / f"run_{timestamp}"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.vehicle_ports = vehicle_ports or {
            1: 14551, 2: 14561, 3: 14571, 4: 14581, 5: 14591
        }
        self.connections = {}  # vehicle_id -> MAVLink connection
        self.running = False
        
        # CSV files and writers per vehicle
        self.csv_files = {}
        self.csv_writers = {}
        
        # Accumulated vehicle state (stores latest values for each field)
        self.vehicle_state = {}  # vehicle_id -> {field: value}
        self.last_log_time = {}  # vehicle_id -> last logged timestamp
        self.last_logged_state = {}  # vehicle_id -> last logged state (for change detection)
        self.log_count = {}  # Track number of logs per vehicle
        
        # CSV columns
        self.fieldnames = [
            'timestamp', 'time_boot_ms', 'vehicle_id', 'mode', 'armed',
            'lat', 'lon', 'alt',
            'roll', 'pitch', 'yaw',
            'airspeed', 'groundspeed'
        ]
        
        print(f"📊 Logger initialized for {len(self.vehicle_ports)} vehicles")
        print(f"   Output: {self.output_dir}")
        print(f"   Ports: {self.vehicle_ports}")
    
    def connect(self):
        """Connect to each vehicle on its dedicated port and request message rates"""
        print(f"\n🔌 Logger connecting to vehicles...")
        
        # Define message IDs and their desired intervals (in microseconds)
        message_rates = {
            'HEARTBEAT': (0, 100000),           # 10 Hz (100ms interval)
            'SYSTEM_TIME': (2, 20000),          # 50 Hz (20ms interval)
            'ATTITUDE': (30, 10000),            # 100 Hz (10ms interval) - ULTRA HIGH RATE
            'GLOBAL_POSITION_INT': (33, 20000), # 50 Hz (20ms interval)
            'VFR_HUD': (74, 20000),             # 50 Hz (20ms interval)
        }
        
        print("📊 Requesting message intervals:")
        for msg_name, (msg_id, interval_us) in message_rates.items():
            rate_hz = 1_000_000 / interval_us
            print(f"   {msg_name} (ID {msg_id}): {rate_hz:.0f} Hz")
        
        # Connect to each vehicle on its separate port
        for vehicle_id, port in self.vehicle_ports.items():
            try:
                conn_string = f"udp:127.0.0.1:{port}"
                self.connections[vehicle_id] = mavutil.mavlink_connection(conn_string)
                print(f"  ✅ Vehicle {vehicle_id} logger connected on port {port}")
                
                # Request message rates for this vehicle
                for msg_name, (msg_id, interval_us) in message_rates.items():
                    self.connections[vehicle_id].mav.command_long_send(
                        vehicle_id, 1,
                        mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL,
                        0,
                        msg_id, interval_us, 0, 0, 0, 0, 0
                    )
                    time.sleep(0.01)
                    
            except Exception as e:
                print(f"  ❌ Vehicle {vehicle_id} logger failed on port {port}: {e}")
                return False
        
        time.sleep(1)
        print("✅ All loggers connected with ultra-high-rate intervals")
        print("   ATTITUDE @ 100 Hz, Position/Speed @ 50 Hz, each on dedicated port!")
        return True
    
    def setup_csv(self, vehicle_id: int):
        """Setup CSV file for a vehicle"""
        if vehicle_id in self.csv_files:
            return
        
        filename = self.output_dir / f'vehicle_{vehicle_id}_log.csv'
        f = open(filename, 'w', newline='')
        writer = csv.DictWriter(f, fieldnames=self.fieldnames)
        writer.writeheader()
        f.flush()  # Ensure header is written immediately
        
        self.csv_files[vehicle_id] = f
        self.csv_writers[vehicle_id] = writer
        self.log_count[vehicle_id] = 0
        
        print(f"📝 Started logging Vehicle {vehicle_id} → {filename}")
    
    def update_vehicle_state(self, vehicle_id: int, data: dict):
        """Update accumulated vehicle state with new data"""
        if vehicle_id not in self.vehicle_state:
            self.vehicle_state[vehicle_id] = {}
            self.last_log_time[vehicle_id] = time.time() - 0.2  # Initialize to allow first write
            self.last_logged_state[vehicle_id] = {}  # Initialize empty state for first write
        
        # Update only the fields present in this update
        self.vehicle_state[vehicle_id].update(data)
    
    def write_vehicle_log(self, vehicle_id: int):
        """Write accumulated vehicle state to CSV only when NEW data arrives"""
        if vehicle_id not in self.csv_writers:
            self.setup_csv(vehicle_id)
        
        current_time = time.time()
        state = self.vehicle_state.get(vehicle_id, {})
        
        # Check if ANY critical field has changed (not just time_boot_ms)
        last_state = self.last_logged_state.get(vehicle_id, {})
        
        # Key fields to check for changes
        key_fields = ['roll', 'pitch', 'yaw', 'lat', 'lon', 'alt', 'time_boot_ms', 'mode', 'armed']
        
        # Check if this is first log or if any key field changed
        has_new_data = False
        if not last_state:
            has_new_data = True  # First log for this vehicle
        else:
            for field in key_fields:
                current_val = state.get(field, 0)
                last_val = last_state.get(field, -999)  # Use sentinel value
                if current_val != last_val:
                    has_new_data = True
                    break
        
        # Only log if we have NEW data
        if not has_new_data:
            return  # Skip - no new data, would be duplicate
        
        # Rate limiting: don't log faster than 100 Hz even with new data
        time_since_last = current_time - self.last_log_time.get(vehicle_id, 0)
        if time_since_last < 0.01:
            return  # Skip if too soon (prevents burst logging)
        
        self.last_log_time[vehicle_id] = current_time
        
        # Prepare complete row with current state
        row = {
            'timestamp': current_time,
            'vehicle_id': vehicle_id
        }
        
        # Fill in all fields from accumulated state
        state = self.vehicle_state.get(vehicle_id, {})
        for field in self.fieldnames:
            if field not in ['timestamp', 'vehicle_id']:
                row[field] = state.get(field, 0.0)  # Default to 0.0 instead of empty
        
        # Write the row
        try:
            self.csv_writers[vehicle_id].writerow(row)
            self.log_count[vehicle_id] = self.log_count.get(vehicle_id, 0) + 1
            
            # Save this state as last logged state for change detection
            self.last_logged_state[vehicle_id] = dict(state)  # Copy current state
            
            # Flush every 5 writes for safety
            if self.log_count[vehicle_id] % 5 == 0:
                self.csv_files[vehicle_id].flush()
        except Exception as e:
            print(f"❌ Error writing log for Vehicle {vehicle_id}: {e}")
    
    def start_logging(self):
        """Start logging loop - polls all vehicle connections"""
        self.running = True
        print("\n📊 Starting flight data logging (data-driven, max 100 Hz)...")
        print("   Logs when ANY key field changes (roll/pitch/yaw/position/mode)")
        print("   ATTITUDE @ 100 Hz, Position/Speed @ 50 Hz on SEPARATE ports!")
        
        message_count = 0
        last_status = time.time()
        last_message_time = time.time()
        
        while self.running:
            # Poll each vehicle's dedicated connection
            for vehicle_id, conn in self.connections.items():
                msg = conn.recv_match(blocking=False, timeout=0.001)
                
                if msg:
                    last_message_time = time.time()
                    msg_type = msg.get_type()
                    
                    # Update vehicle state based on message type
                    if msg_type == 'SYSTEM_TIME':
                        self.update_vehicle_state(vehicle_id, {
                            'time_boot_ms': msg.time_boot_ms
                        })
                    
                    elif msg_type == 'HEARTBEAT':
                        # Check if custom mode is enabled before using custom_mode
                        mode_value = msg.custom_mode if (msg.base_mode & mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED) else 0
                        
                        # Check SAFETY_ARMED flag in base_mode
                        armed_status = bool(msg.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED)
                        
                        self.update_vehicle_state(vehicle_id, {
                            'mode': mode_value,
                            'armed': armed_status
                        })
                    
                    elif msg_type == 'GLOBAL_POSITION_INT':
                        self.update_vehicle_state(vehicle_id, {
                            'lat': msg.lat / 1e7,
                            'lon': msg.lon / 1e7,
                            'alt': msg.relative_alt / 1000.0
                        })
                    
                    elif msg_type == 'ATTITUDE':
                        self.update_vehicle_state(vehicle_id, {
                            'roll': math.degrees(msg.roll),
                            'pitch': math.degrees(msg.pitch),
                            'yaw': math.degrees(msg.yaw)
                        })
                    
                    elif msg_type == 'VFR_HUD':
                        self.update_vehicle_state(vehicle_id, {
                            'airspeed': msg.airspeed,
                            'groundspeed': msg.groundspeed
                        })
                    
                    # Try to write log entry
                    self.write_vehicle_log(vehicle_id)
                    
                    message_count += 1
            
            # Status update every 5 seconds
            if time.time() - last_status > 5.0:
                total_logs = sum(self.log_count.values())
                vehicles_logging = len([v for v in self.log_count if self.log_count[v] > 0])
                time_since_msg = time.time() - last_message_time
                
                print(f"📊 Messages: {message_count} | Vehicles: {vehicles_logging}/{len(self.connections)} | Total logs: {total_logs} | Last msg: {time_since_msg:.1f}s ago")
                last_status = time.time()
            
            time.sleep(0.001)  # High rate polling
    
    def stop_logging(self):
        """Stop logging and close files"""
        self.running = False
        
        print("\n📊 Finalizing logs...")
        
        for vehicle_id, f in self.csv_files.items():
            # Final flush
            f.flush()
            f.close()
            
            # Report final count
            log_count = self.log_count.get(vehicle_id, 0)
            filename = self.output_dir / f'vehicle_{vehicle_id}_log.csv'
            print(f"✅ Vehicle {vehicle_id}: {log_count} entries → {filename}")
        
        print("✅ Logging stopped - all files saved")
