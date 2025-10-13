#!/usr/bin/env python3
"""
Quick diagnostic script to check ArduPilot setup
"""

import os
import sys
from pathlib import Path

print("🔍 ArduPilot SITL Setup Checker\n")
print("=" * 60)

# Check current directory
print(f"\n📍 Current directory: {Path.cwd()}")

# Search for ArduPilot
search_paths = [
    Path.cwd(),
    Path.cwd().parent,
    Path.home() / "ardupilot",
    Path("/home") / os.getenv("USER", "ubuntu") / "ardupilot",
]

print(f"\n🔍 Searching for ArduPilot installation...")
print("-" * 60)

found = False
for path in search_paths:
    sim_vehicle = path / "Tools" / "autotest" / "sim_vehicle.py"
    exists = sim_vehicle.exists()
    status = "✅ FOUND" if exists else "❌ Not found"
    print(f"{status}: {sim_vehicle}")
    
    if exists and not found:
        found = True
        print(f"\n🎉 ArduPilot installation found at:")
        print(f"   {path}")
        print(f"\n💡 You can run the test with:")
        print(f"   python3 run_sitl_test.py")

if not found:
    print(f"\n❌ ArduPilot installation not found!")
    print(f"\n💡 Please install ArduPilot or specify path manually:")
    print(f"   python3 run_sitl_test.py --ardupilot-path /path/to/ardupilot")

print("\n" + "=" * 60)

# Check Python version
print(f"\n🐍 Python: {sys.version}")

# Check for pymavlink
try:
    import pymavlink
    print(f"✅ pymavlink installed: {pymavlink.__version__ if hasattr(pymavlink, '__version__') else 'yes'}")
except ImportError:
    print(f"❌ pymavlink NOT installed!")
    print(f"   Install with: pip install pymavlink")

print("\n" + "=" * 60)

