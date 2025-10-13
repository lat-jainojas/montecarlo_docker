#!/bin/bash
# Test single SITL instance to debug startup issues

echo "🔍 Testing single SITL instance in Docker..."
echo ""

docker run --rm -it \
    -v "$(pwd):/ardupilot" \
    --user $(id -u):$(id -g) \
    ardupilot:latest \
    bash -c "cd /ardupilot && python3 Tools/autotest/sim_vehicle.py -v ArduPlane -I 0 --out udp:127.0.0.1:14551 --speedup=5 --sysid 1"

