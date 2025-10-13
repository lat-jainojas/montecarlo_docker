#!/bin/bash
# Check if SITL binary exists and is executable

echo "🔍 Checking SITL binary..."
echo ""

if [ -f "build/sitl/bin/arduplane" ]; then
    echo "✅ Binary exists at: build/sitl/bin/arduplane"
    ls -lh build/sitl/bin/arduplane
    echo ""
    echo "Testing if it's executable in Docker..."
    docker run --rm \
        -v "$(pwd):/ardupilot" \
        --user $(id -u):$(id -g) \
        ardupilot:latest \
        bash -c "cd /ardupilot && ls -la build/sitl/bin/arduplane && file build/sitl/bin/arduplane && ldd build/sitl/bin/arduplane | head -5"
else
    echo "❌ Binary NOT found at: build/sitl/bin/arduplane"
    echo ""
    echo "Building now in Docker..."
    docker run --rm \
        -v "$(pwd):/ardupilot" \
        --user $(id -u):$(id -g) \
        ardupilot:latest \
        bash -c "source ~/.ardupilot_env && cd /ardupilot && ./waf configure --board sitl && ./waf plane"
fi

