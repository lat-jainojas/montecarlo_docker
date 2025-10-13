#!/bin/bash
set -e

echo "🐳 ArduPilot SITL Docker Runner (Isolated)"
echo "=========================================="
echo ""

# Step 1: Build base image if needed
if ! docker images | grep -q "^ardupilot "; then
    echo "📦 Building ArduPilot base Docker image (first time only)..."
    echo "   This takes ~10 minutes, but only happens once!"
    echo ""
    docker build -t ardupilot .
    echo ""
    echo "✅ Base image built successfully!"
    echo ""
fi

# Step 1b: Build SITL runtime image if needed (with iproute2)
if ! docker images | grep -q "^ardupilot-sitl "; then
    echo "📦 Building ArduPilot SITL runtime image..."
    echo "   Adding runtime dependencies (iproute2 for 'ip' command)..."
    echo ""
    docker build -f Dockerfile.sitl -t ardupilot-sitl .
    echo ""
    echo "✅ SITL runtime image built successfully!"
    echo ""
fi

# Step 2: Build ArduPlane SITL binary if not already built
# Build as ardupilot user (not host user) to avoid permission issues
if [ ! -f "build/sitl/bin/arduplane" ] || [ ! -f "build/sitl/.docker_built" ]; then
    if [ -f "build/sitl/bin/arduplane" ] && [ ! -f "build/sitl/.docker_built" ]; then
        echo "⚠️  Existing binary may not be Docker-compatible. Rebuilding..."
        # Clean old build
        rm -rf build/sitl
    else
        echo "🔨 ArduPlane SITL binary not found. Building now..."
    fi
    echo "   This takes ~5 minutes but only happens once!"
    echo ""
    
    # Build as ardupilot user (UID 1000 in container)
    docker run --rm \
        -v "$(pwd):/ardupilot" \
        ardupilot-sitl:latest \
        bash -c "source ~/.ardupilot_env && cd /ardupilot && ./waf configure --board sitl && ./waf plane && touch build/sitl/.docker_built"
    
    # Note: Files will be owned by ardupilot user (UID 1000) in container
    # If your host user is different, you may need to: sudo chown -R $(id -u):$(id -g) build/
    
    echo ""
    echo "✅ ArduPlane SITL binary built successfully in Docker!"
    echo ""
else
    echo "✅ ArduPlane SITL binary already exists (Docker-built), skipping build."
    echo ""
fi

# Step 3: Create flight_logs directory on host if it doesn't exist
mkdir -p flight_logs

# Step 4: Run the SITL simulation in isolated container
echo "🚀 Starting SITL simulation in isolated Docker container..."
echo "   - Fully isolated network namespace"
echo "   - Ports 14551-14591 are internal only"
echo "   - 5 separate SITL instances"
echo "   - 5x speedup"
echo "   - 40 second flight"
echo "   - Logs will be saved to: ./flight_logs/"
echo ""

# Run container WITHOUT --network host (default bridge = isolated)
# Run as ardupilot user (built into image) - same as manual test
# Use -it for interactive terminal (needed for SITL proper I/O handling)
docker run --rm -it \
    -v "$(pwd):/ardupilot" \
    ardupilot-sitl:latest \
    python run_sitl_test.py "$@"

# Note: Log files will be owned by ardupilot user (UID 1000) in container

# Fix permissions on host so user can access logs
echo ""
echo "🔧 Fixing file permissions on host..."
sudo chown -R $(id -u):$(id -g) flight_logs/

# Logs are automatically on host due to volume mount!
echo ""
echo "✅ Simulation complete!"
echo "📊 Logs saved to:"
ls -lh flight_logs/ | tail -n 5
echo ""
echo "Latest run:"
ls -lhd flight_logs/run_* 2>/dev/null | tail -n 1 || echo "No run directories found"
echo ""
echo "🎯 Container was fully isolated and has been destroyed."
echo "   Logs remain on your host machine."

