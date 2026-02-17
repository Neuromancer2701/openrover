# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

OpenRover is a ROS 2 Jazzy differential-drive rover with rocker suspension. It runs on a two-node architecture:

- **AMD Kria KR260** — Motor control (VESC drivers, ros2_control, diff_drive_controller)
- **NVIDIA Jetson Orin** — Perception & navigation (Zed X camera, RTAB-Map SLAM, Nav2)

Both nodes communicate over wired Ethernet using Cyclone DDS.

### Sub-repositories

- **openrover-docker** — Docker Compose infrastructure with per-board Dockerfiles (`Dockerfile.kria`, `Dockerfile.jetson`, `Dockerfile.sim`)
- **openrover-urdf** (`open_rover_model` package) — Robot xacro model and RViz visualization
- **open_rover_sim** — Gazebo Harmonic simulation (launch, world, bridge config)
- **vesc_ros2_control_diff** — Two packages:
  - `vesc_diff_drive` — ros2_control integration with VESC motor controllers via diff_drive_controller
  - `open_rover_bringup` — Top-level launch combining motor control + keyboard teleop

## Docker Compose

```bash
# On KR260 — motor control
docker compose --profile kria up --build

# On Jetson Orin — perception/navigation
docker compose --profile jetson up --build

# Gazebo simulation (dev PC with display)
docker compose --profile sim up --build

# Dev mode (bind-mounts source, interactive shell)
# docker-compose.override.yml is auto-loaded
docker compose --profile kria up
docker exec -it openrover-kria bash
```

Configuration in `.env`: `ROS_DOMAIN_ID`, `KRIA_IP`, `JETSON_IP`, `VESC_LEFT_PORT`, `VESC_RIGHT_PORT`.

## Build Commands

```bash
# Build all packages (from workspace root, e.g. /ros2_ws)
# open_rover_model must be built first (provides xacro used by vesc_diff_drive)
colcon build --packages-select open_rover_model
colcon build --packages-select vesc_diff_drive open_rover_bringup

# Or build everything at once (colcon resolves dependency order)
colcon build

# Source after building
source install/setup.bash
```

## Launch Commands

```bash
# Visualization only (no hardware required)
ros2 launch open_rover_model view_robot.launch.py

# Full robot bringup (VESC hardware required on /dev/ttyACM0 and /dev/ttyACM1)
ros2 launch open_rover_bringup open_rover.launch.py

# Control stack only (no teleop keyboard)
ros2 launch vesc_diff_drive vesc_diff_drive.launch.py

# Gazebo simulation (no hardware required)
ros2 launch open_rover_sim sim.launch.py
```

## Architecture

```
open_rover_bringup (top-level)
├── vesc_diff_drive.launch.py
│   ├── robot_state_publisher (xacro → TF)
│   ├── ros2_control_node (controller_manager @ 100Hz)
│   ├── joint_state_broadcaster (spawned first)
│   └── diff_drive_controller (spawned after JSB, cmd_vel → wheel velocities, odom @ 50Hz)
└── teleop_twist_keyboard (keyboard → /cmd_vel)
```

Hardware: Two VESC ESCs on serial — left wheel `/dev/ttyACM0` (ID 100), right wheel `/dev/ttyACM1` (ID 200). Velocity command range ±100.

## URDF/Xacro Model

Single source of truth: `openrover-urdf/src/open_rover_model/urdf/open_rover.urdf.xacro`

Xacro arguments:
- `use_ros2_control` (default: false) — includes VESC hardware interface blocks
- `use_camera` (default: false) — includes Zed X camera mount, optical frame, IMU link
- `use_sim` (default: false) — includes Gazebo plugins, materials, simulated sensors
- `vesc_left_port` / `vesc_right_port` — configurable serial device paths

The `view_robot.launch.py` processes xacro with `use_ros2_control=false`. The `vesc_diff_drive.launch.py` processes with `use_ros2_control=true`. Both use `xacro.process_file()`.

## Key Robot Parameters

- Wheel joints: `type="continuous"` (unlimited rotation)
- Wheel radius: 0.15m, wheel separation: 0.7985m
- Rocker joint: revolute ±30° (passive, no actuation)
- 4 wheels total: back pair on main_frame, front pair on rocker
- Only back wheels are actively controlled via VESC
- Controller config: `position_feedback: false`, `enable_odom_tf: true`, `cmd_vel_timeout: 0.5`
- Zed X camera: 164x32x37mm, mounted on front cross-member (conditional)

## Package Types

- `open_rover_model`: Python/ament_python (setup.py) — provides xacro, launch, RViz config
- `open_rover_sim`: Python/ament_python (setup.py) — Gazebo simulation launch, world, bridge config
- `vesc_diff_drive`: C++/ament_cmake — installs launch/config only, depends on `open_rover_model` for xacro
- `open_rover_bringup`: C++/ament_cmake (launch files only)

## Key Dependencies

- `xacro` — URDF macro processing
- `vesc_driver` (external: ros-drivers/vesc) — hardware interface plugin, built from source
- `ros2_control`, `ros2_controllers` — control framework
- `diff_drive_controller` — differential drive kinematics
- `teleop_twist_keyboard` — keyboard input
- `rmw_cyclonedds_cpp` — DDS middleware for multi-machine comms

## DDS Multi-Machine Setup

Cyclone DDS with unicast peer discovery configured in `openrover-docker/cyclonedds.xml`. Both boards must have `ROS_DOMAIN_ID` set identically and `RMW_IMPLEMENTATION=rmw_cyclonedds_cpp`.

## Documentation

- `docs/SYSTEM_ARCHITECTURE.md` — Full system design, node graph, TF tree, topic flow
- `docs/CHANGELOG.md` — Phase-by-phase record of all changes
- `docs/NETWORKING.md` — Multi-machine DDS setup and troubleshooting
- `docs/HARDWARE_SETUP.md` — BOM, VESC config, wiring, assembly
- `docs/SETUP_PHASE1_MOTOR_CONTROL.md` — Step-by-step: VESC setup, Docker build, drive test
- `docs/SETUP_PHASE2_URDF_CAMERA.md` — Step-by-step: xacro verification, RViz, camera mount
- `docs/SETUP_PHASE3_SIMULATION.md` — Step-by-step: Gazebo launch, teleop in sim, sensor verification
- `PLAN.md` — Implementation roadmap (Phases 1-7)
