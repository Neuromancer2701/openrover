# OpenRover System Architecture

## 1. System Overview

OpenRover is a ROS 2 Jazzy outdoor differential-drive rover with passive rocker suspension. The system is distributed across two compute nodes connected by wired Ethernet, each running in Docker containers.

```
                        ┌──────────────────────────┐
                        │      Operator Laptop      │
                        │  (RViz, monitoring, SSH)   │
                        └────────────┬───────────────┘
                                     │ WiFi (dev/monitoring only)
                                     │
    ═══════════════════════════════ Ethernet Switch ══════════════════════════════
                    │                                          │
    ┌───────────────┴──────────────────┐     ┌─────────────────┴────────────────┐
    │   AMD Kria KR260 — Motor Node    │     │  NVIDIA Jetson Orin — Perception │
    │                                  │     │                                  │
    │  ┌────────────────────────────┐  │     │  ┌────────────────────────────┐  │
    │  │  Docker: openrover-kria    │  │     │  │  Docker: openrover-jetson  │  │
    │  │                            │  │     │  │                            │  │
    │  │  robot_state_publisher     │  │     │  │  zed_ros2_wrapper          │  │
    │  │  ros2_control_node         │  │     │  │  robot_localization (EKF)  │  │
    │  │  joint_state_broadcaster   │  │     │  │  rtabmap_ros (SLAM)        │  │
    │  │  diff_drive_controller     │  │     │  │  nav2 stack                │  │
    │  └────────────┬───────────────┘  │     │  └────────────────────────────┘  │
    │               │                  │     │               │                  │
    │         Serial (USB)             │     │          USB 3.0                 │
    │        ┌──────┴───────┐          │     │               │                  │
    │   /dev/ttyACM0   /dev/ttyACM1    │     │         Zed X Camera             │
    │    VESC Left      VESC Right     │     │                                  │
    │    (ID: 100)      (ID: 200)      │     │                                  │
    └──────────────────────────────────┘     └──────────────────────────────────┘
              │                │
         Left Wheel       Right Wheel
        (back_left)       (back_right)
```

### Design Rationale

**Why two compute nodes?** The KR260's FPGA fabric provides deterministic real-time serial communication for motor control, while the Jetson Orin's GPU handles computationally intensive perception (depth processing, visual SLAM, path planning). Separating them also isolates motor safety — if the perception stack crashes, the motor controller's `cmd_vel_timeout` safely stops the wheels.

**Why Docker?** Reproducible builds across both arm64 platforms, dependency isolation, and the ability to version the entire software stack. Docker Compose profiles (`kria`, `jetson`) allow each board to run only its relevant services.

**Why Cyclone DDS?** Default FastDDS uses multicast, which is unreliable across network segments. Cyclone DDS with explicit unicast peers guarantees discovery between the two boards over a point-to-point Ethernet link.

## 2. Hardware Specifications

### Chassis

| Parameter | Value |
|-----------|-------|
| Frame footprint | 760mm x 760mm |
| Tube size | 38.5mm square steel |
| Ground clearance (to frame) | ~280mm |
| Total mass (est.) | ~28 kg |

### Drive System

| Parameter | Value |
|-----------|-------|
| Drive type | Differential (2WD rear) |
| Wheel radius | 0.15m (300mm diameter) |
| Wheel width | 0.11m (110mm) |
| Wheel separation (track) | 0.7985m |
| Motor controllers | 2x VESC ESC |
| Velocity command range | ±100 units |
| Control loop rate | 100 Hz |
| Odometry publish rate | 50 Hz |

### Suspension

| Parameter | Value |
|-----------|-------|
| Type | Passive front rocker |
| Rocker range | ±30° (±0.5236 rad) |
| Rocker axis | X-axis (roll) |
| Contact points | 4 wheels always in contact |
| Back wheels | Fixed to main_frame |
| Front wheels | Attached to rocker link |

### Compute

| Board | Role | Architecture |
|-------|------|-------------|
| AMD Kria KR260 | Motor control | arm64, FPGA |
| NVIDIA Jetson Orin | Perception, SLAM, Nav | arm64, CUDA GPU |

### Sensors (Planned)

| Sensor | Model | Interface | Data |
|--------|-------|-----------|------|
| Stereo camera | Zed X | USB 3.0 to Jetson | RGB, depth, point cloud |
| IMU | Zed X built-in | via Zed SDK | 6-axis accel/gyro |
| Wheel encoders | VESC built-in | via VESC serial | Velocity feedback |

## 3. Software Architecture

### 3.1 ROS 2 Node Graph

```
┌─ KR260 ──────────────────────────────────────────────────────────────────┐
│                                                                          │
│  robot_state_publisher          ros2_control_node (controller_manager)   │
│  ├─ Publishes: /tf, /tf_static  ├─ Loads: VescLeftHardwareInterface      │
│  └─ Param: robot_description    ├─ Loads: VescRightHardwareInterface     │
│                                 │                                        │
│                                 ├─► joint_state_broadcaster              │
│                                 │   └─ Publishes: /joint_states          │
│                                 │                                        │
│                                 └─► diff_drive_controller                │
│                                     ├─ Subscribes: /cmd_vel              │
│                                     ├─ Publishes: /odom, /tf (odom→base) │
│                                     └─ Config: position_feedback=false   │
│                                                                          │
└──────────────────────────────────────────────────────────────────────────┘

┌─ Jetson Orin (future phases) ────────────────────────────────────────────┐
│                                                                          │
│  zed_wrapper                    robot_localization (EKF)                  │
│  ├─ Publishes: /zed/rgb/...     ├─ Fuses: wheel odom + VIO + IMU        │
│  ├─ Publishes: /zed/depth/...   ├─ Publishes: /odometry/filtered        │
│  ├─ Publishes: /zed/odom (VIO)  └─ Publishes: /tf (odom→base_link)      │
│  └─ Publishes: /zed/imu/data                                            │
│                                                                          │
│  rtabmap                        nav2 stack                               │
│  ├─ Subscribes: depth, rgb,     ├─ bt_navigator                         │
│  │   /odometry/filtered         ├─ planner_server                        │
│  ├─ Publishes: /rtabmap/map     ├─ controller_server                     │
│  └─ Mode: mapping | localization├─ costmap_2d (global + local)           │
│                                 └─ recovery_server                       │
│                                                                          │
└──────────────────────────────────────────────────────────────────────────┘
```

### 3.2 TF Tree

```
map (published by RTAB-Map in localization mode)
 └── odom (published by diff_drive_controller OR EKF)
      └── base_link
           ├── main_frame (fixed)
           │    ├── back_left_wheel_link (continuous joint, Y-axis)
           │    ├── back_right_wheel_link (continuous joint, Y-axis)
           │    │
           │    └── camera_mount_link (fixed, on front cross-member top)
           │         └── zed_camera_link (fixed, 164x32x37mm body)
           │              ├── zed_camera_optical_frame (fixed, Z-fwd/X-right/Y-down)
           │              └── zed_imu_link (fixed, offset per datasheet)
           │
           └── front_rocker_link (revolute joint, X-axis, ±30°)
                ├── front_left_wheel_link (continuous joint, Y-axis)
                └── front_right_wheel_link (continuous joint, Y-axis)
```

Camera frames are conditional — only included when `use_camera=true` in the xacro.

### 3.3 Topic Flow

```
Teleop / Nav2                    Motor Control                    Sensors
─────────────                    ─────────────                    ───────

teleop_twist_keyboard ──►  /cmd_vel  ──► diff_drive_controller
         OR                                    │
nav2 controller_server ──► /cmd_vel            ├──► VESC serial ──► Wheels
                                               │
                                               ├──► /odom
                                               └──► /tf (odom→base_link)

                              VESC encoders ──► /joint_states

Zed X ──► /zed/rgb/image_rect_color  ──► rtabmap ──► /rtabmap/map ──► nav2
      ──► /zed/depth/depth_registered ──►                              costmap
      ──► /zed/odom                   ──► EKF ──► /odometry/filtered
      ──► /zed/imu/data               ──►
```

### 3.4 Launch Hierarchy

```
open_rover_bringup/open_rover.launch.py (current top-level)
├── vesc_diff_drive/vesc_diff_drive.launch.py
│   ├── robot_state_publisher
│   ├── ros2_control_node
│   ├── spawner: joint_state_broadcaster
│   └── spawner: diff_drive_controller (waits for JSB via OnProcessExit)
└── teleop_twist_keyboard (in xterm)

open_rover_sim/sim.launch.py (simulation, no hardware)
├── gz_sim.launch.py (Gazebo Harmonic server + GUI)
├── robot_state_publisher (URDF with use_sim=true, use_camera=true)
├── ros_gz_sim create (spawns rover into Gazebo)
└── ros_gz_bridge (bridges cmd_vel, odom, sensors, clock)

Future full_system.launch.py (Phase 6):
├── mode: "teleop_only" | "mapping" | "navigation"
├── [KR260] vesc_diff_drive.launch.py
├── [Jetson] zed_camera.launch.py
├── [Jetson] ekf.launch.py
├── [Jetson] slam.launch.py (mapping mode)
├── [Jetson] navigation.launch.py (navigation mode)
└── [Jetson] teleop_twist_keyboard (teleop/mapping modes)
```

## 4. Docker Infrastructure

### Container Architecture

```
docker-compose.yml
├── kria-motor (profile: kria)
│   ├── Image: Dockerfile.kria (ros:jazzy-ros-base)
│   ├── Network: host mode
│   ├── Devices: /dev/ttyACM0, /dev/ttyACM1
│   ├── DDS: Cyclone DDS with unicast peers
│   └── Runs: vesc_diff_drive.launch.py
│
└── jetson-perception (profile: jetson)
    ├── Image: Dockerfile.jetson (L4T + ROS 2 Jazzy)
    ├── Network: host mode
    ├── Runtime: nvidia (GPU passthrough)
    ├── DDS: Cyclone DDS with unicast peers
    └── Runs: perception/navigation launches

docker-compose.override.yml (dev mode)
├── Bind-mounts source code for live editing
└── Drops to interactive shell instead of auto-launching
```

### Environment Configuration (.env)

| Variable | Purpose | Default |
|----------|---------|---------|
| `ROS_DOMAIN_ID` | DDS domain isolation | `0` |
| `RMW_IMPLEMENTATION` | DDS middleware | `rmw_cyclonedds_cpp` |
| `KRIA_IP` | KR260 network address | `192.168.1.10` |
| `JETSON_IP` | Orin network address | `192.168.1.11` |
| `VESC_LEFT_PORT` | Left motor serial device | `/dev/ttyACM0` |
| `VESC_RIGHT_PORT` | Right motor serial device | `/dev/ttyACM1` |
| `ZED_SERIAL_NUMBER` | Zed X camera ID | `0` |

## 5. URDF Model

**Source file:** `openrover-urdf/src/open_rover_model/urdf/open_rover.urdf.xacro` (single source of truth)

### Xacro Arguments

| Argument | Default | Purpose |
|----------|---------|---------|
| `use_ros2_control` | `false` | Include VESC hardware interface blocks |
| `use_camera` | `false` | Include Zed X camera mount and sensor frames |
| `use_sim` | `false` | Include Gazebo Harmonic plugins, materials, and simulated sensors |
| `vesc_left_port` | `/dev/ttyACM0` | Left VESC serial device |
| `vesc_right_port` | `/dev/ttyACM1` | Right VESC serial device |

### Link/Joint Summary

| Link | Parent Joint | Type | Condition | Purpose |
|------|-------------|------|-----------|---------|
| `base_link` | (root) | — | always | Robot origin, TF reference |
| `main_frame` | `main_frame_joint` | fixed | always | Chassis: rails, cross-members, legs, sheet metal box |
| `front_rocker_link` | `front_rocker_joint` | revolute (X, ±30°) | always | Rocker: pivot bar + 2 legs |
| `back_left_wheel_link` | `back_left_wheel_joint` | continuous (Y) | always | Driven wheel |
| `back_right_wheel_link` | `back_right_wheel_joint` | continuous (Y) | always | Driven wheel |
| `front_left_wheel_link` | `front_left_wheel_joint` | continuous (Y) | always | Passive wheel |
| `front_right_wheel_link` | `front_right_wheel_joint` | continuous (Y) | always | Passive wheel |
| `camera_mount_link` | `camera_mount_joint` | fixed | `use_camera` | Mount bracket on front cross-member |
| `zed_camera_link` | `zed_camera_joint` | fixed | `use_camera` | Zed X body (164x32x37mm) |
| `zed_camera_optical_frame` | `zed_camera_optical_joint` | fixed | `use_camera` | Optical convention (Z-fwd) |
| `zed_imu_link` | `zed_imu_joint` | fixed | `use_camera` | Built-in IMU |

### ros2_control Hardware Interfaces (conditional on `use_ros2_control`)

| Interface | Plugin | Port | VESC ID | Joint |
|-----------|--------|------|---------|-------|
| `VescLeftHardwareInterface` | `vesc_driver/VescHardwareInterface` | configurable | 100 | `back_left_wheel_joint` |
| `VescRightHardwareInterface` | `vesc_driver/VescHardwareInterface` | configurable | 200 | `back_right_wheel_joint` |

Each provides a `velocity` command interface (range ±100) and a `velocity` state interface.

## 6. Package Index

| Package | Type | Location | Runs On | Purpose |
|---------|------|----------|---------|---------|
| `open_rover_model` | ament_python | `openrover-urdf/src/` | Any | URDF model, RViz visualization |
| `vesc_diff_drive` | ament_cmake | `vesc_ros2_control_diff/` | KR260 | Motor control, ros2_control config |
| `open_rover_bringup` | ament_cmake | `vesc_ros2_control_diff/` | KR260 | Top-level launch (motor + teleop) |
| `open_rover_perception` | ament_cmake | (Phase 4) | Jetson | Zed X camera, EKF, RTAB-Map |
| `open_rover_navigation` | ament_cmake | (Phase 6) | Jetson | Nav2 stack |
| `open_rover_sim` | ament_python | `open_rover_sim/` | Dev PC | Gazebo Harmonic simulation |

## 7. External Dependencies

| Dependency | Source | Version | Purpose |
|------------|--------|---------|---------|
| `vesc_driver` | github.com/ros-drivers/vesc (ros2 branch) | Built from source | VESC serial hardware interface |
| `ros2_control` | apt: `ros-jazzy-ros2-control` | Jazzy | Controller manager framework |
| `ros2_controllers` | apt: `ros-jazzy-ros2-controllers` | Jazzy | diff_drive_controller, JSB |
| `teleop_twist_keyboard` | apt: `ros-jazzy-teleop-twist-keyboard` | Jazzy | Keyboard control |
| `rmw_cyclonedds_cpp` | apt: `ros-jazzy-rmw-cyclonedds-cpp` | Jazzy | DDS middleware |
| `ros_gz_sim` | apt: `ros-jazzy-ros-gz-sim` | Jazzy | Gazebo Harmonic simulation |
| `ros_gz_bridge` | apt: `ros-jazzy-ros-gz-bridge` | Jazzy | Gazebo ↔ ROS 2 topic bridging |
| `ros_gz_image` | apt: `ros-jazzy-ros-gz-image` | Jazzy | Gazebo image transport |
| `zed-ros2-wrapper` | github.com/stereolabs/zed-ros2-wrapper | Built from source | Zed X camera driver (Phase 4) |
| `rtabmap_ros` | github.com/introlab/rtabmap_ros (ros2) | Built from source | Visual SLAM (Phase 5) |
| `robot_localization` | apt: `ros-jazzy-robot-localization` | Jazzy | EKF sensor fusion (Phase 4) |
| `nav2` | apt: `ros-jazzy-navigation2` | Jazzy | Autonomous navigation (Phase 6) |
