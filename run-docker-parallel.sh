#!/bin/bash
set -e

# Number of parallel containers to run
PARALLEL_COUNT=${1:-3}  # Default to 3 if not specified

echo "🐳 ArduPilot SITL Docker - Parallel Runner"
echo "=========================================="
echo "   Running $PARALLEL_COUNT isolated containers in parallel"
echo "   Each container is fully isolated with its own network"
echo "   Logs will be saved to timestamped subdirectories"
echo ""

# Check if Docker images exist
if ! docker images | grep -q "^ardupilot "; then
    echo "❌ Docker image 'ardupilot:latest' not found!"
    echo "   Please run: ./run-docker.sh first to build the images"
    exit 1
fi

if ! docker images | grep -q "^ardupilot-sitl "; then
    echo "❌ Docker image 'ardupilot-sitl:latest' not found!"
    echo "   Please run: ./run-docker.sh first to build the images"
    exit 1
fi

# Check if SITL binary exists
if [ ! -f "build/sitl/bin/arduplane" ] || [ ! -f "build/sitl/.docker_built" ]; then
    echo "❌ ArduPlane SITL binary not found or not Docker-built!"
    echo "   Please run: ./run-docker.sh first to build the binary"
    exit 1
fi

echo "✅ Prerequisites met (image + binary exist)"
echo ""

# Create array to store container PIDs
declare -a PIDS=()

# Launch containers in parallel
echo "🚀 Launching $PARALLEL_COUNT containers..."
for i in $(seq 1 $PARALLEL_COUNT); do
    echo "   Container $i: Starting in background..."
    
    docker run --rm -t \
        -v "$(pwd):/ardupilot" \
        ardupilot-sitl:latest \
        python run_sitl_test.py > "docker_run_${i}.log" 2>&1 &
    
    PIDS+=($!)
    echo "   Container $i: PID ${PIDS[$i-1]} (log: docker_run_${i}.log)"
    
    # Small delay to stagger startup
    sleep 2
done

echo ""
echo "✅ All $PARALLEL_COUNT containers launched!"
echo ""
echo "📊 Monitor logs in real-time with:"
for i in $(seq 1 $PARALLEL_COUNT); do
    echo "   tail -f docker_run_${i}.log"
done
echo ""
echo "⏳ Waiting for all containers to complete..."
echo ""

# Wait for all containers to complete
for i in $(seq 1 $PARALLEL_COUNT); do
    PID=${PIDS[$i-1]}
    echo "⏳ Waiting for Container $i (PID $PID)..."
    wait $PID
    EXIT_CODE=$?
    if [ $EXIT_CODE -eq 0 ]; then
        echo "   ✅ Container $i completed successfully"
    else
        echo "   ⚠️  Container $i exited with code $EXIT_CODE"
    fi
done

echo ""
echo "🎉 All containers completed!"
echo ""

# Fix permissions on logs
echo "🔧 Fixing file permissions on host..."
sudo chown -R $(id -u):$(id -g) flight_logs/

echo ""
echo "📊 Summary of all runs:"
ls -lhtr flight_logs/ | tail -n $((PARALLEL_COUNT + 3))
echo ""
echo "🎯 All $PARALLEL_COUNT containers were fully isolated and have been destroyed."
echo "   Logs remain on your host machine in separate timestamped folders."
echo ""
echo "📝 Container logs saved to: docker_run_1.log, docker_run_2.log, docker_run_3.log"

