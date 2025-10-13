# ArduPilot SITL Docker Guide 🐳

Complete guide for running the ArduPilot SITL orchestrator in an isolated Docker container.

---

## 📋 Overview

This setup allows you to run the entire SITL simulation (5 ArduPlane vehicles, parallel arming, high-frequency logging) inside a **fully isolated Docker container**.

### Key Features:
- ✅ **Complete isolation** - Container has its own network namespace
- ✅ **No host pollution** - Ports are internal to container
- ✅ **Reproducible** - Same environment every time
- ✅ **Clean state** - Each run starts fresh
- ✅ **Logs persist** - Saved to your host machine via volume mount
- ✅ **Ready for parallel execution** - Multiple containers can run simultaneously (future)

---

## 🚀 Quick Start

### 1. Make the script executable (one time)
```bash
chmod +x run-docker.sh
```

### 2. Run the simulation
```bash
./run-docker.sh
```

That's it! 

**First run:** Takes ~15 minutes total:
- ~10 minutes to build the Docker image
- ~5 minutes to build ArduPlane SITL binary

**Subsequent runs:** Instant! ⚡

---

## 📁 What Happens

```
┌─────────────────────────────────────────────────────┐
│  YOUR PC (Host)                                     │
│                                                     │
│  ./run-docker.sh  ──► Starts container             │
│  ./flight_logs/   ◄── Logs appear here in real-time│
│                                                     │
└──────────────────┬──────────────────────────────────┘
                   │
                   │ Volume Mount (shared folder)
                   │
┌──────────────────▼──────────────────────────────────┐
│  DOCKER CONTAINER (Isolated Linux Environment)     │
│                                                     │
│  Network: Isolated (127.0.0.1 internal only)       │
│  Ports: 14551-14591 (not visible to host)          │
│                                                     │
│  Runs: run_sitl_test.py                            │
│    ├─ Launches 5 SITL instances                    │
│    ├─ Parallel arming (all vehicles)               │
│    ├─ Logger @ 100 Hz                              │
│    └─ Writes to /ardupilot/flight_logs/            │
│                                                     │
│  After completion: Container destroyed             │
│                   Logs remain on host!             │
└─────────────────────────────────────────────────────┘
```

---

## 🔍 Architecture Details

### Network Isolation

**Without `--network host`** (our setup):
- Each container gets its own isolated network namespace
- Ports `127.0.0.1:14551-14591` exist only inside the container
- SITL and Logger communicate internally via these ports
- No conflicts with your host or other containers
- **Perfect for running multiple containers in parallel** (future use)

### File System

- **Your code is mounted** from `./` to `/ardupilot` inside the container
- **Logs are written** to `/ardupilot/flight_logs/` inside the container
- **Volume mount makes them visible** on your host at `./flight_logs/`
- **Real-time sync** - logs appear as they're being written
- **Persist after container exits** - even if container crashes

### Data Flow

```
Inside Container:
SITL Process 1 (127.0.0.1:14551)
    ↓ UDP MAVLink
Logger Process (connects to 127.0.0.1:14551)
    ↓ Processes messages
Writes to: /ardupilot/flight_logs/run_XXX/vehicle_1.csv
    ↓ Volume mount
Appears on Host: ./flight_logs/run_XXX/vehicle_1.csv
```

---

## 🛠️ Advanced Usage

### Custom Parameters

Pass arguments directly to `run_sitl_test.py`:

```bash
# 10x speedup, 60 second flight
./run-docker.sh --speedup 10 --duration 60

# Custom ArduPilot path
./run-docker.sh --ardupilot-path /custom/path
```

### Rebuild Docker Image

If you update ArduPilot dependencies:

```bash
docker build -t ardupilot .
```

### Clean Docker Cache

Remove all Docker images and start fresh:

```bash
docker system prune -a
```

### View Running Containers

```bash
docker ps
```

### Stop All Containers

```bash
docker stop $(docker ps -aq)
```

---

## 📊 Expected Output

### First Run (Image + Binary Build):
```
🐳 ArduPilot SITL Docker Runner (Isolated)
==========================================

📦 Building ArduPilot Docker image (first time only)...
   This takes ~10 minutes, but only happens once!

[... Docker build output ...]

✅ Base image built successfully!

🔨 ArduPlane SITL binary not found. Building now...
   This takes ~5 minutes but only happens once!

[... WAF build output ...]

✅ ArduPlane SITL binary built successfully!

🚀 Starting SITL simulation in isolated Docker container...
   - Fully isolated network namespace
   - Ports 14551-14591 are internal only
   - 5 separate SITL instances
   - 5x speedup
   - 40 second flight
   - Logs will be saved to: ./flight_logs/

[... SITL orchestrator output ...]

✅ Simulation complete!
📊 Logs saved to:
-rw-r--r-- 1 user user  256K Oct 10 12:34 vehicle_1_log.csv
-rw-r--r-- 1 user user  255K Oct 10 12:34 vehicle_2_log.csv
-rw-r--r-- 1 user user  254K Oct 10 12:34 vehicle_3_log.csv
-rw-r--r-- 1 user user  256K Oct 10 12:34 vehicle_4_log.csv
-rw-r--r-- 1 user user  255K Oct 10 12:34 vehicle_5_log.csv

Latest run:
drwxr-xr-x 2 user user 4.0K Oct 10 12:34 flight_logs/run_20251010_123456

🎯 Container was fully isolated and has been destroyed.
   Logs remain on your host machine.
```

### Subsequent Runs (Instant):
```
🐳 ArduPilot SITL Docker Runner (Isolated)
==========================================

🚀 Starting SITL simulation in isolated Docker container...
[... runs immediately ...]
```

---

## 🔧 Troubleshooting

### "docker: command not found"
Install Docker:
```bash
# Ubuntu/Debian
sudo apt-get install docker.io
sudo usermod -aG docker $USER
# Log out and back in
```

### "Permission denied"
Make script executable:
```bash
chmod +x run-docker.sh
```

### "Cannot connect to Docker daemon"
Start Docker service:
```bash
sudo systemctl start docker
```

### Logs not appearing
Check volume mount:
```bash
docker run --rm -v "$(pwd):/ardupilot" ardupilot:latest ls -la /ardupilot/flight_logs
```

### Container exits immediately
Check for errors:
```bash
docker run --rm -v "$(pwd):/ardupilot" ardupilot:latest python3 run_sitl_test.py
```

---

## 📚 Files Created

- **`run-docker.sh`** - Main entry point script
- **`run_sitl_test.py`** - Modified to detect Docker (line 116)
- **`Dockerfile`** - Base ArduPilot image (already existed)
- **`README-DOCKER.md`** - This file

---

## 🎯 Benefits Over Native Execution

| Feature | Native | Docker (Isolated) |
|---------|--------|------------------|
| Dependency management | Manual | Automated |
| Environment isolation | ❌ No | ✅ Yes |
| Reproducibility | ⚠️ Varies | ✅ Guaranteed |
| Parallel execution | ⚠️ Port conflicts | ✅ No conflicts |
| Clean state | ❌ Manual cleanup | ✅ Automatic |
| Cross-platform | ⚠️ OS-dependent | ✅ Works everywhere |

---

## 🚀 Future: Parallel Execution

The isolated architecture is designed to support running **multiple containers simultaneously**:

```bash
# Future capability (not yet implemented)
./run-docker.sh run1 &
./run-docker.sh run2 &
./run-docker.sh run3 &
wait
```

Each container will be completely isolated with no port conflicts!

---

## 📖 References

Based on the [ArduPilot Docker Guide](https://discuss.ardupilot.org/t/ardupilot-and-docker-part-1/90532) with adaptations for SITL orchestration.

---

## ✅ Summary

**Single command to run everything in isolation:**
```bash
./run-docker.sh
```

**What you get:**
- ✅ Fully isolated simulation
- ✅ Logs saved to `./flight_logs/`
- ✅ Container automatically destroyed
- ✅ Ready for future parallel execution

**First run:** ~15 minutes (builds Docker image + ArduPlane binary)  
**Subsequent runs:** Instant! 🚀

