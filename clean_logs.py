#!/usr/bin/env python3
"""
Clean up old flight logs
"""

import shutil
from pathlib import Path

logs_dir = Path("flight_logs")

if logs_dir.exists():
    print(f"🧹 Removing old logs from: {logs_dir}")
    shutil.rmtree(logs_dir)
    print(f"✅ Old logs cleaned!")
else:
    print(f"ℹ️ No logs directory found (already clean)")

print(f"\n💡 Next run will create fresh, properly formatted logs!")

