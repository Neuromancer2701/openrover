# OpenRover Implementation Plan

## System Architecture Overview

```
┌─────────────────────────────────┐     Ethernet     ┌──────────────────────────────────┐
│  AMD Kria KR260 (Motor Node)    │◄───────────────►│  NVIDIA Jetson Orin (Perception) │
│                                 │   ROS 2 DDS      │                                  │
│  - vesc_driver (left/right)     │                  │  - zed_ros2_wrapper              │
│  - ros2_control_node            │                  │  - rtabmap_ros                   │
│  - diff_drive_controller        │                  │  - nav2 stack                    │
│  - joint_state_broadcaster      │                  │  - robot_localization (EKF)       │
│  - robot_state_publisher        │                  │                                  │
│  Serial: /dev/ttyACM0, ACM1    │                  │  USB: Zed X camera               │
└─────────────────────────────────┘                  └──────────────────────────────────┘
```

Two Docker Compose environments (one per board), sharing a common ROS 2 DDS domain over wired Ethernet.

---

## Phase 1: Foundation — Docker Compose & Repo Consolidation ✓ COMPLETE

**Completed:** 2026-02-16. See `docs/CHANGELOG.md` for detailed changes.

**Summary:**
- [x] Docker Compose with `kria` and `jetson` profiles, per-board Dockerfiles, Cyclone DDS config
- [x] Fixed wheel joints: `revolute` → `continuous` in both URDFs
- [x] Added `position_feedback: false`, `enable_odom_tf`, `cmd_vel_timeout` to controllers.yaml
- [x] Fixed launch file: spawner sequencing via `OnProcessExit`, removed redundant URDF argument
- [x] Fixed package.xml: maintainer, license, added missing `robot_state_publisher` dependency
- [ ] **Pending hardware test:** Verify on KR260 with VESC controllers connected

---

## Phase 2: URDF Consolidation & Camera Integration ✓ COMPLETE

**Completed:** 2026-02-16. See `docs/CHANGELOG.md` for detailed changes.

**Summary:**
- [x] Converted both static URDFs to single `open_rover.urdf.xacro` with xacro:arg conditionals
- [x] Created wheel macro to eliminate 4x duplication
- [x] Added Zed X camera links: `camera_mount_link`, `zed_camera_link`, `zed_camera_optical_frame`, `zed_imu_link`
- [x] Updated both launch files to use `xacro.process_file()` with appropriate mappings
- [x] Removed duplicate URDF from `vesc_diff_drive/urdf/`
- [x] Added xacro + open_rover_model dependencies to package.xml files
- [x] Updated Dockerfile.kria build order for new dependency chain

---

## Phase 3: Gazebo Simulation ✓ COMPLETE

**Completed:** 2026-02-17. See `docs/CHANGELOG.md` for detailed changes.

**Summary:**
- [x] Added `use_sim` xacro argument with Gazebo material colors, wheel friction, diff_drive plugin, joint state publisher, simulated depth/RGB cameras, and IMU
- [x] Created `open_rover_sim` package with `sim.launch.py`, `outdoor.sdf` world (50m x 50m with obstacles), and `gz_bridge.yaml` config
- [x] Added `Dockerfile.sim` and `sim` profile to Docker Compose
- [ ] **Pending validation:** Verify sim in Gazebo Harmonic (cmd_vel → wheels, camera topics, TF tree)

---

## Phase 4: Perception Stack (Jetson Orin)

### 4.1 Zed X ROS 2 integration

**Work items:**
- [ ] Add `zed-ros2-wrapper` to Jetson Dockerfile (build from source for Jazzy)
- [ ] Create `zed_camera.launch.py` in a new `open_rover_perception` package:
  - Launch `zed_wrapper` node with Zed X (`camera_model: zedx`)
  - Configure topics:
    - `/zed/rgb/image_rect_color` — color image
    - `/zed/depth/depth_registered` — aligned depth
    - `/zed/point_cloud/cloud_registered` — 3D point cloud
    - `/zed/odom` — visual-inertial odometry
    - `/zed/imu/data` — IMU
  - Set `publish_tf: false` (we'll handle TF ourselves via robot_localization)
  - Set `pos_tracking_enabled: true` for VIO
- [ ] Create `zed_config.yaml` with camera parameters:
  - Resolution, FPS, depth mode, confidence threshold
  - Coordinate frame settings matching URDF

### 4.2 Sensor fusion with robot_localization

**Work items:**
- [ ] Add `robot_localization` EKF node to fuse:
  - Wheel odometry from `diff_drive_controller` (`/diff_drive_controller/odom`)
  - Zed X VIO (`/zed/odom`)
  - Zed X IMU (`/zed/imu/data`)
- [ ] Create `ekf.yaml` config:
  ```yaml
  ekf_filter_node:
    ros__parameters:
      frequency: 50.0
      odom_frame: odom
      base_link_frame: base_link
      world_frame: odom
      odom0: /diff_drive_controller/odom    # wheel odom
      odom0_config: [false, false, false,    # x, y, z
                     false, false, false,    # roll, pitch, yaw
                     true,  true,  false,    # vx, vy, vz
                     false, false, true,     # vroll, vpitch, vyaw
                     false, false, false]    # ax, ay, az
      odom1: /zed/odom                       # visual-inertial odom
      odom1_config: [true,  true,  true,
                     true,  true,  true,
                     false, false, false,
                     false, false, false,
                     false, false, false]
      imu0: /zed/imu/data
      imu0_config: [false, false, false,
                    true,  true,  true,
                    false, false, false,
                    true,  true,  true,
                    true,  true,  true]
  ```
- [ ] Disable `odom → base_link` TF from `diff_drive_controller` (let EKF publish it instead)
- [ ] Verify fused odometry is smooth and accurate

---

## Phase 5: SLAM — Mapping with RTAB-Map

### 5.1 RTAB-Map integration

**Work items:**
- [ ] Add `rtabmap_ros` to Jetson Dockerfile
- [ ] Create `slam.launch.py` in `open_rover_perception`:
  - Launch `rtabmap` node in mapping mode
  - Subscribe to:
    - `/zed/rgb/image_rect_color`
    - `/zed/depth/depth_registered`
    - Fused odometry from EKF (`/odometry/filtered`)
  - Configure for outdoor use:
    - `Mem/IncrementalMemory: true` (mapping mode)
    - `RGBD/ProximityBySpace: true` (loop closure)
    - `Reg/Strategy: 0` (visual features)
    - `Vis/MinInliers: 15` (outdoor needs more inliers)
    - Grid map generation for Nav2: `Grid/FromDepth: true`
- [ ] Create `rtabmap_config.yaml` with tuned parameters for outdoor environments
- [ ] Output topics:
  - `/rtabmap/map` — 2D occupancy grid (for Nav2)
  - `/rtabmap/cloud_map` — 3D point cloud map
  - `/rtabmap/mapData` — full map data for saving/loading
- [ ] Map save/load workflow:
  - `ros2 service call /rtabmap/save_map` to save after mapping session
  - Launch with `localization: true` to reuse saved map

### 5.2 Mapping workflow

- [ ] Document the mapping procedure:
  1. Launch full stack in mapping mode
  2. Teleoperate rover through the area
  3. Save map via RTAB-Map service
  4. Re-launch in localization mode with saved map

---

## Phase 6: Navigation with Nav2

### 6.1 Nav2 stack integration

**Work items:**
- [ ] Add `nav2_bringup` and dependencies to Jetson Dockerfile
- [ ] Create `navigation.launch.py` in a new `open_rover_navigation` package:
  - Launch Nav2 stack with:
    - `bt_navigator` — behavior tree navigation
    - `planner_server` — global path planning (NavFn or Smac)
    - `controller_server` — local trajectory tracking (DWB or MPPI)
    - `costmap_2d` — global and local costmaps
    - `recoveries_server` — recovery behaviors (spin, back up, wait)
    - `waypoint_follower` — multi-point navigation
- [ ] Create `nav2_params.yaml`:
  ```yaml
  # Key parameters for outdoor differential drive
  controller_server:
    ros__parameters:
      controller_plugins: ["FollowPath"]
      FollowPath:
        plugin: "dwb_core::DWBLocalPlanner"
        min_vel_x: -0.3
        max_vel_x: 1.0
        max_vel_theta: 1.0
        min_speed_xy: 0.0
        max_speed_xy: 1.0
        acc_lim_x: 1.5
        decel_lim_x: -2.0
        acc_lim_theta: 2.0
        robot_radius: 0.55  # bounding circle for 760x760mm frame + wheels

  local_costmap:
    ros__parameters:
      width: 5
      height: 5
      resolution: 0.05
      plugins: ["obstacle_layer", "inflation_layer"]
      obstacle_layer:
        observation_sources: depth_camera
        depth_camera:
          topic: /zed/depth/depth_registered
          sensor_model: depth_camera
          max_obstacle_height: 2.0
          min_obstacle_height: 0.1

  global_costmap:
    ros__parameters:
      resolution: 0.1
      plugins: ["static_layer", "obstacle_layer", "inflation_layer"]
      static_layer:
        map_topic: /rtabmap/map  # from RTAB-Map
  ```
- [ ] Create `nav2_behavior_tree.xml` or use default NavToPose BT
- [ ] Configure costmap for outdoor terrain:
  - Inflation radius accounting for rover size (0.55m robot radius)
  - Depth camera obstacle detection
  - No static map required for exploration (use rolling costmap)

### 6.2 System-level bringup

**Work items:**
- [ ] Create `open_rover_bringup/launch/full_system.launch.py` — master launch:
  ```
  full_system.launch.py
  ├── mode argument: "mapping" | "navigation" | "teleop_only"
  │
  ├── [KR260 launches — via remote launch or separate compose service]
  │   └── vesc_diff_drive.launch.py (motor control)
  │
  └── [Jetson launches]
      ├── zed_camera.launch.py (perception)
      ├── ekf.launch.py (sensor fusion)
      ├── slam.launch.py (if mode=mapping)
      ├── rtabmap_localization.launch.py (if mode=navigation, loads saved map)
      ├── navigation.launch.py (if mode=navigation)
      └── teleop_twist_keyboard (if mode=teleop_only or mode=mapping)
  ```
- [ ] Since KR260 and Orin are separate machines, bringup will be:
  - `docker compose --profile kria up` on the KR260
  - `docker compose --profile jetson up` on the Orin
  - Or: a top-level script that ssh's into both boards and starts their services
- [ ] Create `launch_robot.sh` convenience script for full system start

---

## Phase 7: Testing & Validation

### 7.1 Integration testing checklist

- [ ] **TF tree verification** — full chain must be continuous:
  ```
  map → odom → base_link → main_frame → back_*_wheel_link
                    │
                    └→ front_rocker_link → front_*_wheel_link
                    └→ camera_mount_link → zed_camera_link → zed_camera_optical_frame
  ```
- [ ] **Topic flow verification:**
  - `/cmd_vel` → diff_drive_controller → VESC → wheel motion
  - Wheel encoders → `/diff_drive_controller/odom`
  - Zed X → `/zed/odom`, `/zed/depth/*`, `/zed/rgb/*`
  - EKF → `/odometry/filtered` (fused)
  - RTAB-Map → `/rtabmap/map` (2D grid)
  - Nav2 → `/cmd_vel` (autonomous)
- [ ] **Outdoor mapping test** — map a 50m x 50m area, verify loop closure
- [ ] **Autonomous navigation test** — set waypoints, verify rover navigates and avoids obstacles
- [ ] **Multi-machine latency test** — verify DDS comms between KR260 and Orin < 10ms

### 7.2 DDS multi-machine config

- [ ] Cyclone DDS unicast config for both machines:
  ```xml
  <CycloneDDS>
    <Domain>
      <General>
        <Interfaces>
          <NetworkInterface name="eth0" />
        </Interfaces>
      </General>
      <Discovery>
        <Peers>
          <Peer address="192.168.1.10"/>  <!-- KR260 -->
          <Peer address="192.168.1.11"/>  <!-- Orin -->
        </Peers>
      </Discovery>
    </Domain>
  </CycloneDDS>
  ```
- [ ] Set `ROS_DOMAIN_ID` identically on both machines
- [ ] Test with `ros2 topic list` from each machine seeing the other's topics

---

## Package Structure (Final State)

```
openrover/
├── docker-compose.yml              # Multi-service: kria-motor, jetson-perception
├── .env                            # ROS_DOMAIN_ID, device paths, IPs
├── CLAUDE.md
├── openrover-docker/
│   ├── Dockerfile.kria             # KR260 motor control image
│   ├── Dockerfile.jetson           # Orin perception/nav image
│   └── cyclonedds.xml              # DDS multi-machine config
├── openrover-urdf/
│   └── src/open_rover_model/
│       └── urdf/
│           └── open_rover.urdf.xacro   # Single source of truth (replaces both .urdf files)
├── vesc_ros2_control_diff/
│   ├── vesc_diff_drive/            # Motor control (runs on KR260)
│   └── open_rover_bringup/         # System-level launch
├── open_rover_perception/          # NEW: Zed X + RTAB-Map + EKF (runs on Orin)
│   ├── launch/
│   │   ├── zed_camera.launch.py
│   │   ├── ekf.launch.py
│   │   └── slam.launch.py
│   └── config/
│       ├── zed_config.yaml
│       ├── ekf.yaml
│       └── rtabmap_config.yaml
├── open_rover_navigation/          # NEW: Nav2 stack (runs on Orin)
│   ├── launch/
│   │   └── navigation.launch.py
│   └── config/
│       └── nav2_params.yaml
└── open_rover_sim/                 # NEW: Gazebo simulation
    ├── launch/
    │   └── sim.launch.py
    ├── worlds/
    │   └── outdoor.sdf
    └── config/
        └── gazebo_bridge.yaml
```

---

## Implementation Order & Dependencies

```
Phase 1 ──► Phase 2 ──► Phase 3 (can start early, parallel with Phase 2)
   │            │            │
   │            │            ▼
   │            │        Phase 4 (needs Zed X hardware OR sim)
   │            │            │
   │            │            ▼
   │            │        Phase 5 (needs perception working)
   │            │            │
   │            │            ▼
   │            │        Phase 6 (needs SLAM map)
   │            │            │
   ▼            ▼            ▼
                Phase 7 (integration testing)
```

Phase 1 is the immediate priority — it unblocks everything else and fixes current bugs that would prevent the motor control stack from working.
