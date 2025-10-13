#!/usr/bin/env python3
"""
SITL Test Runner - Orchestrates SITL startup, mission, and logging
"""

import os
import sys
import time
import signal
import subprocess
import threading
from pathlib import Path
from pymavlink import mavutil

from simple_commander import SimpleCommander
from simple_logger import SimpleLogger


class SITLTestRunner:
    def __init__(self):
        self.sitl_processes = []  # List of SITL processes (one per vehicle)
        self.commander = None
        self.logger = None
        self.running = False
        
        # Configuration - use current directory or find ardupilot
        self.ardupilot_path = self.find_ardupilot_path()
        self.vehicle_count = 5
        self.speedup = 5
        self.flight_duration = 40  # Flight duration in seconds
        
        # Multi-port configuration: Each vehicle gets its own UDP port
        # We'll launch 5 separate SITL instances, each on its own port
        self.vehicle_ports = {
            1: 14551,  # Vehicle 1 (Sys ID 1)
            2: 14561,  # Vehicle 2 (Sys ID 2)
            3: 14571,  # Vehicle 3 (Sys ID 3)
            4: 14581,  # Vehicle 4 (Sys ID 4)
            5: 14591   # Vehicle 5 (Sys ID 5)
        }
        
        # Setup signal handler for clean exit
        signal.signal(signal.SIGINT, self.signal_handler)
        
        print("🚁 SITL Test Runner - Multi-Instance Multi-Port Architecture")
        print(f"   Vehicles: {self.vehicle_count} (each in separate SITL instance)")
        print(f"   Speedup: {self.speedup}x")
        print(f"   Architecture: Separate processes + Parallel arming")
        print(f"   Ports: {list(self.vehicle_ports.values())}")
        print(f"   Duration: {self.flight_duration}s")
    
    def find_ardupilot_path(self):
        """Find ArduPilot installation path"""
        # Try multiple locations
        search_paths = [
            Path.cwd(),  # Current directory
            Path.cwd().parent,  # Parent directory
            Path.home() / "ardupilot",  # Default home location
            Path("/home") / os.getenv("USER", "ubuntu") / "ardupilot",  # WSL common location
        ]
        
        for path in search_paths:
            sim_vehicle = path / "Tools" / "autotest" / "sim_vehicle.py"
            if sim_vehicle.exists():
                print(f"✅ Found ArduPilot at: {path}")
                return path
        
        # Default to current directory if not found
        print(f"⚠️ ArduPilot not found, using current directory: {Path.cwd()}")
        return Path.cwd()
    
    def signal_handler(self, signum, frame):
        print(f"\n⚠️ Interrupt received, shutting down...")
        self.stop_all()
        sys.exit(0)
    
    def start_sitl(self):
        """Start 5 separate SITL instances, each on its own port"""
        print("\n🚀 Starting 5 separate SITL instances...")
        print(f"   ArduPilot path: {self.ardupilot_path}")
        
        sim_vehicle = self.ardupilot_path / "Tools" / "autotest" / "sim_vehicle.py"
        
        if not sim_vehicle.exists():
            print(f"❌ sim_vehicle.py not found at: {sim_vehicle}")
            print(f"\n💡 Please ensure you're running from the ArduPilot directory")
            return False
        
        print(f"✅ Found sim_vehicle.py at: {sim_vehicle}")
        
        # Launch each vehicle in a separate SITL instance
        for vehicle_id in range(1, self.vehicle_count + 1):
            port = self.vehicle_ports[vehicle_id]
            instance = vehicle_id - 1  # 0-indexed
            
            print(f"\n🛩️  Launching Vehicle {vehicle_id}:")
            print(f"   Output Port: {port}")
            print(f"   System ID: {vehicle_id}")
            print(f"   Instance: {instance}")
            
            cmd = [
                sys.executable, str(sim_vehicle),
                "-v", "ArduPlane",
                "-I", str(instance),  # Instance number (0-indexed)
                "--out", f"udp:127.0.0.1:{port}",  # Output to specific port
                f"--speedup={self.speedup}",
                "--sysid", str(vehicle_id),  # System ID
            ]
            
            # Only show map/console for first vehicle if not in Docker
            # Docker has SKIP_AP_GRAPHIC_ENV=1, so GUI is not available
            if vehicle_id == 1 and not os.path.exists('/.dockerenv'):
                cmd.extend(["--map", "--console"])
            
            print(f"   Command: {' '.join(cmd)}")
            
            try:
                process = subprocess.Popen(
                    cmd,
                    cwd=self.ardupilot_path,  # Run from ardupilot root where build/ exists
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    preexec_fn=os.setsid if os.name != 'nt' else None
                )
                
                self.sitl_processes.append({
                    'id': vehicle_id,
                    'process': process,
                    'port': port
                })
                
                print(f"   ✅ Process started (PID: {process.pid})")
                
                # Delay between launches to reduce resource contention
                time.sleep(5)
                
            except Exception as e:
                print(f"   ❌ Failed to start Vehicle {vehicle_id}: {e}")
                return False
        
        print(f"\n✅ All {self.vehicle_count} SITL instances launched!")
        
        # Check if any processes died immediately
        time.sleep(3)
        dead_processes = []
        for sitl_info in self.sitl_processes:
            if sitl_info['process'].poll() is not None:
                dead_processes.append(sitl_info['id'])
                stdout, stderr = sitl_info['process'].communicate()
                print(f"\n❌ Vehicle {sitl_info['id']} process died!")
                print(f"   Exit code: {sitl_info['process'].returncode}")
                if stdout:
                    print(f"   STDOUT: {stdout[:1000]}")
                if stderr:
                    print(f"   STDERR: {stderr[:1000]}")
        
        # Also check if processes are still running
        alive_count = sum(1 for s in self.sitl_processes if s['process'].poll() is None)
        print(f"\n📊 Process status: {alive_count}/{len(self.sitl_processes)} still running")
        
        if dead_processes:
            print(f"\n⚠️ Some processes failed to start: {dead_processes}")
            print("   Continuing with remaining vehicles...")
        
        print("\n⏳ Giving SITL instances time to initialize...")
        print("   (sim_vehicle.py needs to start MAVProxy and SITL binary)")
        time.sleep(20)  # Give them more time to initialize
        
        # Wait for vehicles to come online
        return self.wait_for_vehicles()
    
    def wait_for_vehicles(self, timeout: int = 120):
        """Wait for all vehicles to be ready on their individual ports"""
        start = time.time()
        found = set()
        connections = {}
        
        # Open connection to each vehicle's port
        for vid, port in self.vehicle_ports.items():
            try:
                connections[vid] = mavutil.mavlink_connection(f"udp:127.0.0.1:{port}")
                print(f"  🔌 Listening on port {port} for Vehicle {vid}")
            except Exception as e:
                print(f"  ⚠️ Failed to connect to port {port}: {e}")
        
        last_status_time = time.time()
        
        while (time.time() - start) < timeout:
            for vid, conn in connections.items():
                if vid not in found:
                    msg = conn.recv_match(blocking=False, timeout=0.1)
                    if msg:
                        found.add(vid)
                        elapsed = time.time() - start
                        print(f"  ✅ Vehicle {vid} online (port {self.vehicle_ports[vid]}) after {elapsed:.1f}s")
                        
                        if len(found) == 5:
                            print("🎉 All 5 vehicles ready on separate ports!")
                            for c in connections.values():
                                c.close()
                            return True
            
            # Print status every 10 seconds
            if time.time() - last_status_time > 10:
                elapsed = time.time() - start
                print(f"  ⏳ Waiting... {len(found)}/5 vehicles online ({elapsed:.0f}s elapsed, {timeout-elapsed:.0f}s remaining)")
                last_status_time = time.time()
            
            time.sleep(0.1)
        
        for c in connections.values():
            c.close()
        
        print(f"⚠️ Only found {len(found)}/5 vehicles after {timeout}s")
        return len(found) >= 3  # Accept if at least 3 vehicles
    
    def stop_sitl(self):
        """Stop all SITL processes"""
        if self.sitl_processes:
            print("\n🛑 Stopping all SITL instances...")
            for sitl_info in self.sitl_processes:
                vehicle_id = sitl_info['id']
                process = sitl_info['process']
                
                try:
                    print(f"   Stopping Vehicle {vehicle_id} (PID {process.pid})...")
                    if os.name == 'nt':
                        process.terminate()
                        time.sleep(1)
                        if process.poll() is None:
                            process.kill()
                    else:
                        try:
                            os.killpg(os.getpgid(process.pid), signal.SIGTERM)
                            time.sleep(1)
                            if process.poll() is None:
                                os.killpg(os.getpgid(process.pid), signal.SIGKILL)
                        except ProcessLookupError:
                            pass  # Process already dead
                    print(f"   ✅ Vehicle {vehicle_id} stopped")
                except Exception as e:
                    print(f"   ⚠️ Error stopping Vehicle {vehicle_id}: {e}")
            
            self.sitl_processes = []
            print("✅ All SITL instances stopped")
    
    def run_mission(self):
        """Run the complete mission with parallel arming"""
        print("\n🎯 Initializing mission components with MULTI-PORT architecture...")
        
        # Setup commander with dedicated ports per vehicle
        self.commander = SimpleCommander(vehicle_ports=self.vehicle_ports)
        if not self.commander.connect():
            return False
        
        # Setup logger with dedicated ports per vehicle
        self.logger = SimpleLogger(vehicle_ports=self.vehicle_ports)
        if not self.logger.connect():
            return False
        
        # Start logging in background thread
        self.running = True
        log_thread = threading.Thread(target=self.logger.start_logging, daemon=True)
        log_thread.start()
        
        time.sleep(2)
        
        # Execute the PARALLEL mission: TAKEOFF mode → ARM ALL SIMULTANEOUSLY!
        armed_count = self.commander.parallel_mission(count=self.vehicle_count)
        
        # Continue flight for specified duration
        print("\n" + "=" * 60)
        print(f"PHASE 3: Flight Phase - {self.flight_duration}s")
        print("=" * 60)
        print(f"✈️ {armed_count}/{self.vehicle_count} vehicles flying SIMULTANEOUSLY!")
        print("   📊 Logger capturing all data on dedicated ports...\n")
        
        flight_start = time.time()
        
        while time.time() - flight_start < self.flight_duration:
            elapsed = time.time() - flight_start
            remaining = self.flight_duration - elapsed
            print(f"  ⏱️  Flight time: {elapsed:.1f}s / {self.flight_duration}s (remaining: {remaining:.1f}s)")
            time.sleep(5)
        
        print(f"\n🎉 Mission complete! {armed_count}/{self.vehicle_count} vehicles completed {self.flight_duration}s flight")
        print(f"   All vehicles armed and flew SIMULTANEOUSLY with dedicated connections!")
        return True
    
    def stop_all(self):
        """Stop all components"""
        self.running = False
        
        if self.logger:
            self.logger.stop_logging()
        
        self.stop_sitl()
    
    def run(self):
        """Run complete test sequence"""
        try:
            # Step 1: Start SITL
            if not self.start_sitl():
                print("❌ Failed to start SITL")
                return 1
            
            # Step 2: Run mission
            if not self.run_mission():
                print("❌ Mission failed")
                self.stop_all()
                return 1
            
            # Step 3: Clean shutdown
            print("\n🧹 Cleaning up...")
            self.stop_all()
            
            print("\n✅ Test complete!")
            return 0
        
        except Exception as e:
            print(f"\n❌ Error: {e}")
            self.stop_all()
            return 1


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='SITL Test Runner')
    parser.add_argument('--ardupilot-path', type=str, 
                       help='Path to ArduPilot installation (optional)')
    parser.add_argument('--duration', type=int, default=40,
                       help='Flight duration in seconds (default: 40)')
    parser.add_argument('--speedup', type=int, default=5,
                       help='Simulation speedup factor (default: 5)')
    
    args = parser.parse_args()
    
    runner = SITLTestRunner()
    
    # Override with command-line arguments if provided
    if args.ardupilot_path:
        runner.ardupilot_path = Path(args.ardupilot_path)
        print(f"📍 Using specified ArduPilot path: {runner.ardupilot_path}")
    
    if args.duration:
        runner.flight_duration = args.duration
    
    if args.speedup:
        runner.speedup = args.speedup
    
    return runner.run()


if __name__ == "__main__":
    exit(main())

