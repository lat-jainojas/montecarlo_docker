#!/usr/bin/env python3
"""
Simple Mission Commander - Multi-port architecture with parallel commanding
"""

import time
import threading
from pymavlink import mavutil


class SimpleCommander:
    def __init__(self, vehicle_ports: dict = None):
        """
        Initialize commander with separate connections per vehicle
        
        Args:
            vehicle_ports: Dict mapping vehicle_id -> UDP port (e.g., {1: 14551, 2: 14561, ...})
        """
        self.vehicle_ports = vehicle_ports or {
            1: 14551, 2: 14561, 3: 14571, 4: 14581, 5: 14591
        }
        self.connections = {}  # vehicle_id -> MAVLink connection
        
        # Track current state of each vehicle from heartbeats
        self.vehicle_modes = {}  # vehicle_id -> current custom_mode
        self.vehicle_armed = {}  # vehicle_id -> armed status (from base_mode)
        self.vehicle_system_status = {}  # vehicle_id -> system_status (MAV_STATE)
        self.last_heartbeat = {}  # vehicle_id -> last heartbeat time
        
        print(f"🎮 Commander initialized for {len(self.vehicle_ports)} vehicles")
        print(f"   Ports: {self.vehicle_ports}")
    
    def connect(self):
        """Connect to each vehicle on its dedicated port"""
        print(f"\n🔌 Connecting to vehicles...")
        
        for vehicle_id, port in self.vehicle_ports.items():
            try:
                conn_string = f"udp:127.0.0.1:{port}"
                self.connections[vehicle_id] = mavutil.mavlink_connection(conn_string)
                print(f"  ✅ Vehicle {vehicle_id} connected on port {port}")
            except Exception as e:
                print(f"  ❌ Vehicle {vehicle_id} failed to connect on port {port}: {e}")
                return False
        
        time.sleep(2)
        print("✅ All vehicles connected on separate ports")
        return True
    
    def update_heartbeats(self, timeout: float = 0.5):
        """Update vehicle states from heartbeat messages (all connections)"""
        start = time.time()
        while time.time() - start < timeout:
            for vehicle_id, conn in self.connections.items():
                msg = conn.recv_match(type='HEARTBEAT', blocking=False, timeout=0.01)
                if msg:
                    # Check if custom mode is enabled before using custom_mode
                    if msg.base_mode & mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED:
                        self.vehicle_modes[vehicle_id] = msg.custom_mode
                    else:
                        self.vehicle_modes[vehicle_id] = None
                    
                    # Check SAFETY_ARMED flag in base_mode
                    self.vehicle_armed[vehicle_id] = bool(msg.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED)
                    
                    # Store system_status (MAV_STATE enum)
                    self.vehicle_system_status[vehicle_id] = msg.system_status
                    
                    self.last_heartbeat[vehicle_id] = time.time()
    
    def wait_for_mode(self, vehicle_id: int, target_mode: int, timeout: float = 5.0):
        """Wait for vehicle to reach target mode"""
        start = time.time()
        while time.time() - start < timeout:
            self.update_heartbeats(0.2)
            if self.vehicle_modes.get(vehicle_id) == target_mode:
                return True
            time.sleep(0.1)
        return False
    
    def wait_for_armed(self, vehicle_id: int, target_armed: bool, timeout: float = 5.0):
        """Wait for vehicle to reach target armed state"""
        start = time.time()
        while time.time() - start < timeout:
            self.update_heartbeats(0.2)
            if self.vehicle_armed.get(vehicle_id) == target_armed:
                return True
            time.sleep(0.1)
        return False
    
    def set_mode_takeoff(self, vehicle_id: int):
        """Set TAKEOFF mode (custom_mode 13)"""
        print(f"📤 Setting TAKEOFF mode for Vehicle {vehicle_id}...")
        
        conn = self.connections.get(vehicle_id)
        if not conn:
            print(f"  ❌ Vehicle {vehicle_id}: No connection")
            return False
        
        for attempt in range(3):
            # Send SET_MODE with CUSTOM_MODE_ENABLED flag in base_mode
            conn.mav.set_mode_send(
                vehicle_id,
                mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
                13  # TAKEOFF mode (ArduPlane custom_mode)
            )
            
            # Verify via heartbeat
            if self.wait_for_mode(vehicle_id, 13, timeout=2.0):
                print(f"  ✅ Vehicle {vehicle_id}: TAKEOFF mode confirmed")
                return True
            else:
                print(f"  ⚠️ Vehicle {vehicle_id}: TAKEOFF retry {attempt + 1}/3")
        
        print(f"  ❌ Vehicle {vehicle_id}: TAKEOFF mode failed")
        return False
    
    def arm_vehicle(self, vehicle_id: int):
        """Arm vehicle with verification via heartbeat base_mode"""
        print(f"🔧 Arming Vehicle {vehicle_id}...")
        
        conn = self.connections.get(vehicle_id)
        if not conn:
            print(f"  ❌ Vehicle {vehicle_id}: No connection")
            return False
        
        for attempt in range(3):
            # Send ARM command (MAV_CMD_COMPONENT_ARM_DISARM)
            conn.mav.command_long_send(
                vehicle_id, 1,
                mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
                0,
                1,      # param1: 1 = ARM
                21196,  # param2: 21196 = Force arm (bypass safety checks)
                0, 0, 0, 0, 0
            )
            
            # Verify armed status via heartbeat base_mode SAFETY_ARMED flag
            if self.wait_for_armed(vehicle_id, True, timeout=2.0):
                print(f"  ✅ Vehicle {vehicle_id}: ARMED")
                return True
            else:
                print(f"  ⚠️ Vehicle {vehicle_id}: ARM retry {attempt + 1}/3")
        
        print(f"  ❌ Vehicle {vehicle_id}: ARM failed")
        return False
    
    def parallel_mission(self, count: int = 5):
        """Execute parallel mission: TAKEOFF mode → ARM ALL SIMULTANEOUSLY"""
        print(f"\n🎯 Starting PARALLEL Mission for {count} vehicles")
        print(f"   Phase 1: Set TAKEOFF mode for all")
        print(f"   Phase 2: ARM ALL SIMULTANEOUSLY (parallel)\n")
        
        # Phase 1: Set all vehicles to TAKEOFF mode (can be done quickly)
        print("=" * 60)
        print("PHASE 1: Setting TAKEOFF mode")
        print("=" * 60)
        takeoff_mode_count = 0
        for i in range(1, count + 1):
            if self.set_mode_takeoff(i):
                takeoff_mode_count += 1
            time.sleep(0.2)  # Minimal delay
        
        print(f"\n✅ TAKEOFF mode: {takeoff_mode_count}/{count} vehicles\n")
        
        # Phase 2: ARM all vehicles SIMULTANEOUSLY using threads
        print("=" * 60)
        print("PHASE 2: ARM ALL VEHICLES SIMULTANEOUSLY! 🚀")
        print("=" * 60)
        
        arm_results = {}  # vehicle_id -> success bool
        threads = []
        
        def arm_vehicle_thread(vehicle_id):
            """Thread function to arm a single vehicle"""
            result = self.arm_vehicle(vehicle_id)
            arm_results[vehicle_id] = result
        
        # Start all arming threads at once
        print(f"\n🚀 Launching {count} arming threads...")
        for i in range(1, count + 1):
            thread = threading.Thread(target=arm_vehicle_thread, args=(i,), name=f"Arm-Vehicle-{i}")
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        print(f"⏳ Waiting for all vehicles to arm...")
        for thread in threads:
            thread.join()
        
        # Count successes
        armed_count = sum(1 for success in arm_results.values() if success)
        
        print(f"\n✅ Mission complete: {armed_count}/{count} vehicles armed SIMULTANEOUSLY!")
        print(f"   All vehicles should start flying at the SAME time! ⚡\n")
        
        return armed_count
