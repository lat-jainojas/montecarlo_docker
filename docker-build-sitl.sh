#!/bin/bash
# Build ArduPlane SITL binary inside Docker container
# This needs to run before sim_vehicle.py can work

set -e

echo "🔨 Building ArduPlane SITL binary..."
echo ""

# Source the ArduPilot environment
if [ -f ~/.ardupilot_env ]; then
    source ~/.ardupilot_env
fi

cd /ardupilot

# Configure for SITL
echo "⚙️  Configuring build for SITL..."
./waf configure --board sitl

# Build ArduPlane
echo "🔨 Building ArduPlane (this takes ~5 minutes)..."
./waf plane

echo ""
echo "✅ ArduPlane SITL binary built successfully!"
echo ""

