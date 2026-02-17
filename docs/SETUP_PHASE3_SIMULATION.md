# Phase 3 Setup Guide: Gazebo Harmonic Simulation

This guide covers launching the OpenRover in Gazebo Harmonic, driving it with teleop, and verifying simulated sensor data.

## Prerequisites

- ROS 2 Jazzy environment (native or Docker container)
- Gazebo Harmonic installed (`ros-jazzy-ros-gz-sim`, `ros-jazzy-ros-gz-bridge`)
- Phases 1 and 2 completed (packages build successfully)
- A machine with a display (Gazebo requires a GUI)

## 1. Understanding the Simulation Stack

The simulation uses three independent systems:

1. **Gazebo Harmonic** — physics engine and 3D renderer, runs the `outdoor.sdf` world
2. **ros_gz_bridge** — translates Gazebo topics (protobuf) to ROS 2 topics (DDS)
3. **robot_state_publisher** — publishes TF from the xacro (same as hardware)

The xacro is processed with `use_sim=true` and `use_camera=true`, which adds:
- `gz-sim-diff-drive-system` plugin (accepts cmd_vel, publishes odom)
- `gz-sim-joint-state-publisher-system` plugin (publishes joint_states)
- Simulated depth camera, RGB camera, and IMU sensors

## 2. Building

### 2.1 Build open_rover_model (dependency)

```bash
cd /ros2_ws  # or your workspace root
colcon build --packages-select open_rover_model
source install/setup.bash
```

### 2.2 Build open_rover_sim

```bash
colcon build --packages-select open_rover_sim
source install/setup.bash
```

### 2.3 Or Build Everything

```bash
colcon build
source install/setup.bash
```

## 3. Launching the Simulation

### 3.1 Launch with ros2 launch

```bash
ros2 launch open_rover_sim sim.launch.py
```

This starts:
- Gazebo Harmonic with the `outdoor.sdf` world
- The rover spawned at (0, 0, 0.6) — elevated so it drops onto the ground plane
- `robot_state_publisher` publishing TF
- `ros_gz_bridge` bridging topics between Gazebo and ROS 2

### 3.2 Launch with Docker Compose

```bash
# Allow X11 forwarding for Gazebo GUI
xhost +local:docker

# Launch
docker compose --profile sim up --build
```

### 3.3 Launch Arguments

| Argument | Default | Description |
|----------|---------|-------------|
| `use_camera` | `true` | Include simulated cameras and IMU |
| `world` | `outdoor.sdf` | Path to Gazebo world file |

```bash
# Launch without camera
ros2 launch open_rover_sim sim.launch.py use_camera:=false

# Launch with a custom world
ros2 launch open_rover_sim sim.launch.py world:=/path/to/custom.sdf
```

## 4. Driving the Simulated Rover

### 4.1 Keyboard Teleop

In a second terminal:

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

Use `i/j/k/l` keys to drive. The rover should move in the Gazebo viewport.

### 4.2 Manual Velocity Commands

```bash
# Forward at 0.5 m/s
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.5}, angular: {z: 0.0}}" --rate 10

# Spin in place
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.0}, angular: {z: 0.5}}" --rate 10

# Stop
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.0}, angular: {z: 0.0}}" --once
```

## 5. Verifying Simulated Sensors

### 5.1 Check Topics

```bash
ros2 topic list
```

Expected simulation topics (bridged from Gazebo):

```
/clock
/cmd_vel
/joint_states
/odom
/tf
/zed/depth/depth_registered
/zed/imu/data
/zed/rgb/image_rect_color
```

### 5.2 Check Odometry

```bash
ros2 topic echo /odom --once
```

Should show `nav_msgs/msg/Odometry` with position updating as the rover moves.

### 5.3 Check Camera Images

```bash
# Verify image is being published
ros2 topic hz /zed/rgb/image_rect_color
```

Expected: ~15 Hz (matching the xacro sensor update_rate).

To view images, use `rqt_image_view` or:

```bash
ros2 run rqt_image_view rqt_image_view
```

Select `/zed/rgb/image_rect_color` or `/zed/depth/depth_registered` from the dropdown.

### 5.4 Check IMU

```bash
ros2 topic echo /zed/imu/data --once
```

Should show `sensor_msgs/msg/Imu` with orientation, angular velocity, and linear acceleration.

### 5.5 Check TF Tree

```bash
ros2 run tf2_tools view_frames
```

Expected frame chain:
```
odom → base_link → main_frame → back_left_wheel_link
                              → back_right_wheel_link
                              → camera_mount_link → zed_camera_link → ...
       base_link → front_rocker_link → front_left_wheel_link
                                     → front_right_wheel_link
```

### 5.6 Check Joint States

```bash
ros2 topic echo /joint_states --once
```

Should list all wheel joints and the rocker joint with current positions and velocities.

## 6. The Outdoor World

The `outdoor.sdf` world provides a 50m x 50m testing area with:

| Obstacle | Purpose | Location |
|----------|---------|----------|
| Concrete barriers (x2) | Navigation around long obstacles | Various positions, rotated |
| Tree trunks (x2) | Cylindrical obstacle avoidance | (8,-2) and (-6,-5) |
| Bench | Low-profile obstacle detection | (3,-7), rotated |
| L-shaped wall | Loop closure testing for SLAM | (-8,-8) corner |
| Bollard row (x3) | Navigation through narrow gaps | x=10, spaced 2m apart |

The ground plane has grass-like coloring and friction (mu=1.0) suitable for wheeled robot testing.

## 7. Sim-to-Real Parity

The simulation is configured to match the real robot as closely as possible:

| Parameter | Sim | Real |
|-----------|-----|------|
| Wheel separation | 0.7985m | 0.7985m |
| Wheel radius | 0.15m | 0.15m |
| Camera HFOV | 105° | 105° (Zed X) |
| Camera resolution | 1280x720 | 1280x720 |
| Depth range | 0.3-15m | 0.3-15m (Zed X neural depth) |
| IMU rate | 200 Hz | 200 Hz (Zed X IMU) |
| Topic names | `/zed/*`, `/cmd_vel`, `/odom` | Same |

The same launch files and configuration (Phases 4-6) should work in both sim and real with minimal changes.

## 8. Troubleshooting

### Gazebo fails to launch

```
[gz-1] [Err] [Server.cc:116] Unable to find file outdoor.sdf
```

- Ensure `open_rover_sim` is built and sourced: `colcon build --packages-select open_rover_sim && source install/setup.bash`
- Check the world file exists: `ls $(ros2 pkg prefix open_rover_sim --share)/worlds/`

### No robot in Gazebo

- The `create` node may have failed to find `/robot_description`. Check that `robot_state_publisher` is running.
- Look at the Gazebo terminal output for spawn errors.

### No ROS 2 topics from Gazebo

- Verify the bridge is running: `ros2 node list | grep bridge`
- Check bridge config: the Gazebo topic names must match the world name. The default config assumes `world name="outdoor"`.
- Gazebo topics can be inspected directly: `gz topic -l`

### Robot falls through ground

- The spawn height (z=0.6) should be above the ground plane. If the rover falls through, check that the ground plane collision is defined in the SDF.
- Verify wheel collision geometry exists in the xacro.

### X11 / display errors in Docker

```
[gz-1] [Err] [RenderEngine.cc] Unable to create renderer
```

- Run `xhost +local:docker` on the host before launching
- Ensure the `DISPLAY` variable is passed through (set in docker-compose.yml)
- For headless operation, use `gz sim -s` (server only, no GUI)
