# openrover-docker

Docker infrastructure for the OpenRover two-node robot system.

## Architecture

- **KR260 (kria-motor)** — AMD Kria KR260, runs VESC motor control via ros2_control
- **Jetson Orin (jetson-perception)** — NVIDIA Jetson Orin, runs Zed X camera, RTAB-Map SLAM, Nav2

Both nodes communicate over wired Ethernet using Cyclone DDS with unicast peer discovery.

## Quick Start

```bash
# Configure .env with your board IPs and device paths
cp .env.example .env  # or edit .env at repo root

# Build and run on the KR260
docker compose --profile kria up --build

# Build and run on the Jetson Orin
docker compose --profile jetson up --build
```

## Development Mode

The `docker-compose.override.yml` bind-mounts source code for live editing:

```bash
# On KR260 — interactive shell with source mounted
docker compose --profile kria up
docker exec -it openrover-kria bash
# Inside: colcon build && source install/setup.bash && ros2 launch ...
```

## Files

- `Dockerfile.kria` — KR260 motor control image
- `Dockerfile.jetson` — Jetson Orin perception/navigation image
- `cyclonedds.xml` — DDS multi-machine discovery config
