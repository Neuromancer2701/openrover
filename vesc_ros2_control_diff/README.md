# vesc_ros2_control_diff

Motor control and system bringup for the OpenRover. Uses ros2_control with the diff_drive_controller to command two VESC motor controllers over serial.

## Packages

### vesc_diff_drive

Core motor control package. Contains the launch file, controller config, and URDF (with ros2_control hardware interface blocks).

**Launch:**
```bash
colcon build --packages-select vesc_diff_drive
source install/setup.bash
ros2 launch vesc_diff_drive vesc_diff_drive.launch.py
```

**Nodes launched:**
- `robot_state_publisher` — publishes TF tree from URDF
- `ros2_control_node` — controller manager with VESC hardware interfaces
- `joint_state_broadcaster` — publishes `/joint_states`
- `diff_drive_controller` — subscribes to `/cmd_vel`, publishes `/odom`

**Controller config** (`config/controllers.yaml`):
- Update rate: 100 Hz
- Odometry rate: 50 Hz
- Wheel separation: 0.7985m
- Wheel radius: 0.15m
- Position feedback disabled (VESC provides velocity only)
- Command timeout: 0.5s (safety stop)

**Hardware requirements:**
- Left VESC on `/dev/ttyACM0` (ID 100)
- Right VESC on `/dev/ttyACM1` (ID 200)

### open_rover_bringup

Top-level launch that combines motor control with keyboard teleoperation.

**Launch:**
```bash
colcon build --packages-select open_rover_bringup
source install/setup.bash
ros2 launch open_rover_bringup open_rover.launch.py
```

Includes `vesc_diff_drive.launch.py` plus a `teleop_twist_keyboard` node in an xterm window.

## Dependencies

- `open_rover_model` — provides the robot xacro (single source of truth)
- `xacro` — URDF macro processing
- `vesc_driver` — VESC hardware interface plugin (built from source, ros-drivers/vesc ros2 branch)
- `ros2_control`, `ros2_controllers` — control framework
- `robot_state_publisher` — TF publishing
- `teleop_twist_keyboard` — keyboard input

## Note on URDF

This package no longer contains its own URDF. The `vesc_diff_drive` launch file loads the xacro from the `open_rover_model` package with `use_ros2_control=true`, which includes the VESC hardware interface blocks.
