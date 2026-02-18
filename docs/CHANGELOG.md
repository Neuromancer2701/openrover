# OpenRover Changelog

All notable changes to the OpenRover project, organized by implementation phase.

---

## Phase 1: Foundation — Docker Compose & Control Stack Fixes

**Date:** 2026-02-16
**Status:** Complete

### Bug Fixes (vesc_ros2_control_diff)

#### URDF: Wheel joints changed from revolute to continuous
- **Files:** Both `openrover-urdf/.../open_rover.urdf` and `vesc_diff_drive/urdf/open_rover.urdf`
- **Problem:** All 4 wheel joints were `type="revolute"`, which implies bounded rotation and requires `lower`/`upper` limit attributes. Wheels rotate continuously.
- **Fix:** Changed to `type="continuous"` and removed the `<limit>` tags (continuous joints only need effort/velocity limits if desired, but don't require lower/upper).

#### Controller config: Added critical diff_drive_controller parameters
- **File:** `vesc_diff_drive/config/controllers.yaml`
- **Problem:** `diff_drive_controller` defaults to requiring both `position` and `velocity` state interfaces. The VESC hardware interface only provides `velocity`. Without explicit config, the controller would fail to activate with an interface mismatch error.
- **Fix:** Added:
  - `position_feedback: false` — tells controller to use only velocity feedback
  - `enable_odom_tf: true` — explicitly publishes `odom → base_link` transform
  - `open_loop: false` — uses actual VESC encoder data (not command echo)
  - `cmd_vel_timeout: 0.5` — safety: stops wheels if no command received for 500ms

#### Launch file: Fixed spawner race condition
- **File:** `vesc_diff_drive/launch/vesc_diff_drive.launch.py`
- **Problem:** Both controller spawners (`joint_state_broadcaster` and `diff_drive_controller`) launched simultaneously. The diff_drive_controller could attempt activation before the joint_state_broadcaster was ready, causing intermittent failures.
- **Fix:** Used `RegisterEventHandler` with `OnProcessExit` pattern — the diff_drive_controller spawner now waits for the joint_state_broadcaster spawner process to exit before starting.

#### Launch file: Removed redundant robot_state_publisher argument
- **File:** `vesc_diff_drive/launch/vesc_diff_drive.launch.py`
- **Problem:** `robot_state_publisher` was receiving the URDF both as a `robot_description` parameter and as a CLI argument (`arguments=[urdf_path]`). The CLI argument is for the old API and generates warnings.
- **Fix:** Removed `arguments=[urdf_path]`. The `robot_description` parameter is the correct method for ROS 2.

#### Package metadata: Fixed placeholders and missing dependency
- **Files:** `vesc_diff_drive/package.xml`, `open_rover_bringup/package.xml`, `open_rover_model/setup.py`
- **Problem:** Maintainer was `user@todo.todo`, license was `TODO`, and `vesc_diff_drive` was missing a `<depend>robot_state_publisher</depend>` despite using it in its launch file.
- **Fix:** Set maintainer to `Seth M King <king.seth@gmail.com>`, set licenses to Apache-2.0/MIT as appropriate, added missing dependency.

### New Features (Docker Infrastructure)

#### Docker Compose multi-node architecture
- **Files:** `docker-compose.yml`, `docker-compose.override.yml`, `.env`
- **What:** Replaced single manual Dockerfile with Docker Compose supporting two service profiles:
  - `kria` — AMD Kria KR260 motor control container
  - `jetson` — NVIDIA Jetson Orin perception container
- **Usage:** `docker compose --profile kria up --build` on KR260, `docker compose --profile jetson up --build` on Orin

#### Per-board Dockerfiles
- **Files:** `openrover-docker/Dockerfile.kria`, `openrover-docker/Dockerfile.jetson`
- **What:** Separate build environments:
  - Kria: `ros:jazzy-ros-base` + ros2_control + vesc_driver (built from source)
  - Jetson: `dustynv/ros:jazzy-ros-base-l4t-r36.4.0` + Zed SDK + RTAB-Map + Nav2

#### Cyclone DDS multi-machine discovery
- **File:** `openrover-docker/cyclonedds.xml`
- **What:** Unicast peer discovery config. Multicast disabled for reliability over point-to-point Ethernet. Peer IPs configurable via `.env`.

#### Development override
- **File:** `docker-compose.override.yml`
- **What:** Automatically loaded by `docker compose`. Bind-mounts source directories into containers for live editing without rebuilds. Drops to interactive shell instead of auto-launching.

---

## Phase 2: URDF Consolidation & Camera Integration

**Date:** 2026-02-16
**Status:** Complete

### URDF Consolidation to Xacro

#### Converted dual static URDFs to single parameterized xacro
- **File:** `openrover-urdf/src/open_rover_model/urdf/open_rover.urdf.xacro`
- **Problem:** Two URDF files had to be manually kept in sync — a base model in `openrover-urdf` and an extended version with `<ros2_control>` blocks in `vesc_diff_drive/urdf/`. Any model change required editing both files.
- **Fix:** Created a single xacro file with conditional arguments:
  - `use_ros2_control` (default: false) — conditionally includes VESC hardware interface blocks
  - `use_camera` (default: false) — conditionally includes Zed X camera links and frames
  - `vesc_left_port` / `vesc_right_port` — configurable serial device paths
- **Refactoring:** Extracted xacro properties for all repeated constants (tube_size, wheel_radius, etc.) and created a `wheel` macro to eliminate the 4x duplicated wheel link/joint definitions.

#### Removed duplicate URDF from vesc_diff_drive
- **Files removed:** `vesc_diff_drive/urdf/open_rover.urdf`, `vesc_diff_drive/urdf/meshes`
- **Files modified:** `vesc_diff_drive/CMakeLists.txt` (removed `urdf` directory install)
- **What:** The `vesc_diff_drive` launch file now loads the xacro from the `open_rover_model` package share directory. This package is declared as a dependency in `vesc_diff_drive/package.xml`.

#### Removed old static URDF from open_rover_model
- **File removed:** `openrover-urdf/src/open_rover_model/urdf/open_rover.urdf`
- **What:** Replaced entirely by `open_rover.urdf.xacro`. The `setup.py` `glob('urdf/*')` pattern automatically picks up the new file.

### Zed X Camera Integration (URDF)

#### Added camera mount and sensor frames
- **File:** `open_rover.urdf.xacro` (conditional on `use_camera=true`)
- **Links added:**
  - `camera_mount_link` — mount bracket on top of front cross-member (40mm x 40mm x 20mm box)
  - `zed_camera_link` — camera body (164mm x 32mm x 37mm, 240g), forward-facing
  - `zed_camera_optical_frame` — optical convention frame (Z-forward, X-right, Y-down) required by zed_ros2_wrapper and RTAB-Map
  - `zed_imu_link` — Zed X built-in IMU, offset from camera center per datasheet
- **Mount position:** Top of front cross-member, centered (Y=0), pointing forward (+X)

### Launch File Updates

#### Both launch files now use xacro processing
- **Files:** `view_robot.launch.py`, `vesc_diff_drive.launch.py`
- **What:** Both now `import xacro` and call `xacro.process_file()` with appropriate `mappings` dict. The visualization launch uses `use_ros2_control=false`, the hardware launch uses `use_ros2_control=true`.
- **RViz config:** `view_robot.launch.py` now passes `-d robot.rviz` to rviz2 for consistent default view.

### Dependency Updates

#### Added xacro and cross-package dependencies
- `open_rover_model/package.xml` — added `<depend>xacro</depend>`
- `vesc_diff_drive/package.xml` — added `<depend>xacro</depend>` and `<depend>open_rover_model</depend>`
- `Dockerfile.kria` — added `ros-${ROS_DISTRO}-xacro` to apt install, updated build order to build `open_rover_model` first

---

## Phase 3: Gazebo Simulation

**Date:** 2026-02-17
**Status:** Complete

### Gazebo Xacro Blocks

#### Added simulation-conditional blocks to robot xacro
- **File:** `open_rover.urdf.xacro`
- **What:** New `use_sim` argument (default: false). When true, includes:
  - Gazebo material colors for all links (Gazebo ignores URDF `<material>` tags)
  - Wheel friction properties (mu=1.0, mu2=0.5) via `wheel_gazebo` macro
  - `gz-sim-diff-drive-system` plugin for differential drive simulation
  - `gz-sim-joint-state-publisher-system` plugin for all joints
  - Simulated depth camera: 1280x720, 15fps, 105° HFOV, 0.3-15m range
  - Simulated RGB camera: 1280x720, 15fps, 105° HFOV
  - Simulated IMU at 200Hz
  - Camera/IMU sensors are conditional on `use_camera=true` (nested conditional)

### New Package: open_rover_sim

#### Created Gazebo simulation package
- **Files:** `open_rover_sim/` (ament_python package)
- **What:** Complete simulation package containing:
  - `sim.launch.py` — launches Gazebo Harmonic with the rover spawned at z=0.6m, robot_state_publisher, and ros_gz_bridge
  - `worlds/outdoor.sdf` — 50m x 50m ground plane with obstacles for SLAM testing (barriers, tree trunks, bench, L-shaped wall, bollard row)
  - `config/gz_bridge.yaml` — bridges cmd_vel, odom, joint_states, tf, clock, depth/RGB cameras, and IMU between Gazebo and ROS 2
- **Dependencies:** `open_rover_model`, `ros_gz_sim`, `ros_gz_bridge`, `ros_gz_image`

### Docker Updates

#### Added simulation Dockerfile and Compose service
- **File:** `openrover-docker/Dockerfile.sim`
- **What:** `ros:jazzy-ros-base` + Gazebo Harmonic packages (`ros-gz-sim`, `ros-gz-bridge`, `ros-gz-image`)
- **File:** `docker-compose.yml` — new `sim` service under profile `sim`
- **Usage:** `docker compose --profile sim up --build` with X11 forwarding

---

## Phases 1-3 Audit Remediation

**Date:** 2026-02-17
**Status:** Complete

### Docker Fixes

#### Fixed COPY paths escaping build context
- **Files:** `Dockerfile.kria` (lines 45-46), `Dockerfile.sim` (lines 36-37)
- **Problem:** `COPY ../` prefix escapes the Docker build context (set to repo root in `docker-compose.yml`), causing build failure.
- **Fix:** Removed `../` prefix — paths are now relative to repo root (e.g., `COPY vesc_ros2_control_diff` instead of `COPY ../vesc_ros2_control_diff`).

#### Fixed vesc_driver repo URL and pinned commit
- **File:** `Dockerfile.kria` (line 34)
- **Problem:** Referenced non-existent `ros-drivers/vesc` repository. Also unpinned — builds could break from upstream changes.
- **Fix:** Changed to `f1tenth/vesc` (correct repo) and pinned to commit `153998d` on the `ros2` branch.

#### Fixed CycloneDDS env var syntax
- **File:** `cyclonedds.xml` (lines 14-15)
- **Problem:** Used `${VAR:-default}` bash-style fallback syntax, which CycloneDDS XML parser does not support.
- **Fix:** Changed to plain `${KRIA_IP}` / `${JETSON_IP}`. Default values are set in `.env` file.

#### Added IP env vars to Docker Compose
- **File:** `docker-compose.yml`
- **Problem:** `KRIA_IP` and `JETSON_IP` were not passed to containers, so CycloneDDS peer discovery would use empty strings.
- **Fix:** Added both vars to `kria-motor` and `jetson-perception` environment blocks.

#### Created .dockerignore
- **File:** `.dockerignore`
- **What:** Excludes `.git`, `build/`, `install/`, `log/`, `__pycache__`, `docs/` from Docker build context for faster builds and smaller layers.

### RViz Configuration

#### Rewrote robot.rviz to match xacro link names
- **File:** `openrover-urdf/.../config/robot.rviz`
- **Problem:** Referenced pre-Phase-2 link names (`back_left_leg`, `sheet_metal_box`, `pivot_section`, etc.) that no longer exist in the consolidated xacro. Wheel links were missing `_link` suffix.
- **Fix:** Updated Links section to match actual xacro output: `base_link`, `main_frame`, `front_rocker_link`, `*_wheel_link`. Fixed Frame changed from `main_frame` to `base_link`.

### Launch File Fixes

#### Removed xterm prefix from teleop node
- **File:** `open_rover_bringup/launch/open_rover.launch.py`
- **Problem:** `prefix='xterm -e'` fails in Docker/headless environments where xterm is not available.
- **Fix:** Removed prefix. teleop_twist_keyboard reads stdin directly.

#### Removed dead use_camera launch argument from sim
- **File:** `open_rover_sim/launch/sim.launch.py`
- **Problem:** `DeclareLaunchArgument('use_camera')` was declared but never used — xacro is processed at Python parse time, not launch time, so `LaunchConfiguration` values can't be passed to `xacro.process_file()`.
- **Fix:** Removed the argument and added explanatory comment.

#### Bumped spawn height to avoid ground clipping
- **File:** `open_rover_sim/launch/sim.launch.py`
- **Problem:** Spawn Z=0.6m gave ~3mm clearance, causing ground plane clipping on spawn.
- **Fix:** Changed to Z=0.7m for safe clearance during drop-in.

### Gazebo Bridge

#### Fixed sensor topic paths to match Gazebo Harmonic convention
- **File:** `open_rover_sim/config/gz_bridge.yaml`
- **Problem:** Sensor topics used short placeholder paths (`/depth_camera`, `/rgb_camera`, `/imu`) that don't match Gazebo Harmonic's auto-generated topic paths.
- **Fix:** Updated to full paths: `/world/outdoor/model/open_rover/link/<link>/sensor/<sensor>/<type>`. Added header comment noting `gz topic -l` for runtime verification.

### VESC Port Configurability

#### Refactored vesc_diff_drive.launch.py with OpaqueFunction
- **File:** `vesc_diff_drive/launch/vesc_diff_drive.launch.py`
- **Problem:** `xacro.process_file()` ran at Python parse time, before `LaunchConfiguration` values were resolved. VESC serial ports could not be overridden at launch time.
- **Fix:** Wrapped all node creation in `OpaqueFunction(_launch_setup)` which defers execution to launch time. Added `vesc_left_port` and `vesc_right_port` launch arguments.

### Testing

#### Added xacro validation tests
- **File:** `openrover-urdf/.../test/test_xacro.py`
- **What:** 15 pytest tests covering all xacro flag combinations:
  - Base config: 7 links, no ros2_control/gazebo/camera blocks
  - ros2_control: 2 VESC hardware interfaces, velocity command interfaces, custom port passthrough
  - Camera: 4 additional links (mount, body, optical frame, IMU)
  - Simulation: DiffDrive + JointStatePublisher plugins, 3 sensors, Gazebo materials
  - Link name consistency: exact 7-link set verification

### Xacro Annotations

- Added TODO comments for placeholder inertia values (main_frame 1.0/1.0/1.0, rocker 0.1/0.1/0.1) pending CAD measurements
- Added TODO comment on `wheel_joint_z = -0.45275` pending physical robot verification

---

## Phase 4: Perception Stack (Zed X + EKF)
**Status:** Not started

---

## Phase 5: SLAM (RTAB-Map)
**Status:** Not started

---

## Phase 6: Navigation (Nav2)
**Status:** Not started

---

## Phase 7: Integration Testing
**Status:** Not started
