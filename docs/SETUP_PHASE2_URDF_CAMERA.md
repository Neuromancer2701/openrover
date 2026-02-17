# Phase 2 Setup Guide: Xacro Model & Camera Integration

This guide covers building and verifying the consolidated xacro robot model, visualizing it with and without the Zed X camera, and confirming the xacro integrates correctly with the motor control launch.

## Prerequisites

- ROS 2 Jazzy environment (native or Docker container)
- Phase 1 completed (packages build successfully)
- For visualization: a machine with a display (RViz requires a GUI)

## 1. Understanding the Xacro Model

The robot model is now a single parameterized file:

```
openrover-urdf/src/open_rover_model/urdf/open_rover.urdf.xacro
```

It replaces the two old static URDF files and accepts these arguments:

| Argument | Default | When to use |
|----------|---------|-------------|
| `use_ros2_control=true` | `false` | Hardware launch (`vesc_diff_drive.launch.py`) |
| `use_camera=true` | `false` | When Zed X camera is mounted |
| `vesc_left_port=/dev/...` | `/dev/ttyACM0` | Custom serial device path |
| `vesc_right_port=/dev/...` | `/dev/ttyACM1` | Custom serial device path |

## 2. Building

### 2.1 Build open_rover_model

```bash
cd /ros2_ws  # or your workspace root

# open_rover_model must be built first — other packages depend on it
colcon build --packages-select open_rover_model
source install/setup.bash
```

### 2.2 Build vesc_diff_drive (depends on open_rover_model)

```bash
colcon build --packages-select vesc_diff_drive
source install/setup.bash
```

### 2.3 Or Build Everything

```bash
colcon build
source install/setup.bash
```

## 3. Verifying the Xacro

### 3.1 Process Xacro from Command Line

You can generate the URDF XML without launching anything to verify correctness:

```bash
# Base model (visualization only)
xacro $(ros2 pkg prefix open_rover_model --share)/urdf/open_rover.urdf.xacro \
  use_ros2_control:=false use_camera:=false

# With ros2_control blocks (what the hardware launch uses)
xacro $(ros2 pkg prefix open_rover_model --share)/urdf/open_rover.urdf.xacro \
  use_ros2_control:=true use_camera:=false

# With camera
xacro $(ros2 pkg prefix open_rover_model --share)/urdf/open_rover.urdf.xacro \
  use_ros2_control:=false use_camera:=true

# Full configuration
xacro $(ros2 pkg prefix open_rover_model --share)/urdf/open_rover.urdf.xacro \
  use_ros2_control:=true use_camera:=true \
  vesc_left_port:=/dev/vesc_left vesc_right_port:=/dev/vesc_right
```

If any of these produce errors, the xacro has a problem. A successful run outputs valid XML to stdout.

### 3.2 Validate URDF Structure

```bash
# Install check_urdf if needed
sudo apt install liburdfdom-tools

# Pipe xacro output to the URDF checker
xacro $(ros2 pkg prefix open_rover_model --share)/urdf/open_rover.urdf.xacro \
  use_ros2_control:=false use_camera:=true | check_urdf /dev/stdin
```

Expected output:

```
robot name is: open_rover
---------- Successfully Coverage the URDF in a tree ----------
base_link
  main_frame_joint => main_frame
    back_left_wheel_joint => back_left_wheel_link
    back_right_wheel_joint => back_right_wheel_link
    camera_mount_joint => camera_mount_link
      zed_camera_joint => zed_camera_link
        zed_camera_optical_joint => zed_camera_optical_frame
        zed_imu_joint => zed_imu_link
  front_rocker_joint => front_rocker_link
    front_left_wheel_joint => front_left_wheel_link
    front_right_wheel_joint => front_right_wheel_link
```

Without `use_camera:=true`, the camera links won't appear. Both are valid.

## 4. Visualizing in RViz

### 4.1 Base Robot Model (No Camera)

```bash
ros2 launch open_rover_model view_robot.launch.py
```

This launches:
- `robot_state_publisher` with the xacro processed (`use_ros2_control=false`, `use_camera=false`)
- `rviz2` with the saved robot config

You should see the steel frame, rocker assembly (blue), and four black wheels.

### 4.2 Robot Model with Zed X Camera

The default launch uses `use_camera=false`. To visualize with the camera, you can process the xacro manually and publish it:

```bash
# Terminal 1: Publish the robot description with camera enabled
ros2 run robot_state_publisher robot_state_publisher \
  --ros-args -p robot_description:="$(xacro \
    $(ros2 pkg prefix open_rover_model --share)/urdf/open_rover.urdf.xacro \
    use_ros2_control:=false use_camera:=true)"

# Terminal 2: Open RViz
rviz2
```

In RViz:
1. Add a **RobotModel** display
2. Set **Fixed Frame** to `base_link`
3. You should see the camera (dark gray box) mounted on the front cross-member

### 4.3 What to Check in RViz

- **Frame alignment:** The camera should sit on top of the front cross-member, centered, pointing forward
- **No overlapping geometry:** Camera mount bracket should not clip through the cross-member
- **Wheel positions:** All four wheels should be at the bottom of their respective legs
- **Rocker pivot:** The front rocker should articulate if you publish joint states for `front_rocker_joint`

### 4.4 Inspect TF Frames in RViz

1. Add a **TF** display in RViz
2. Expand all frames
3. Verify the tree matches the expected hierarchy:

```
base_link
├── main_frame
│   ├── back_left_wheel_link
│   ├── back_right_wheel_link
│   └── camera_mount_link
│        └── zed_camera_link
│             ├── zed_camera_optical_frame
│             └── zed_imu_link
└── front_rocker_link
     ├── front_left_wheel_link
     └── front_right_wheel_link
```

## 5. Verifying Integration with Motor Control

### 5.1 Check xacro Produces ros2_control Blocks

```bash
xacro $(ros2 pkg prefix open_rover_model --share)/urdf/open_rover.urdf.xacro \
  use_ros2_control:=true | grep -A5 "ros2_control"
```

You should see `VescLeftHardwareInterface` and `VescRightHardwareInterface` blocks with the correct port and VESC ID values.

### 5.2 Test Hardware Launch (Without VESC Hardware)

Even without VESCs connected, you can verify the launch file processes the xacro correctly:

```bash
ros2 launch vesc_diff_drive vesc_diff_drive.launch.py
```

Expected behavior:
- `robot_state_publisher` starts and publishes TF — this confirms xacro processing works
- `ros2_control_node` will fail to open serial ports (expected without hardware)
- The controller spawners will timeout waiting for the controller manager

This confirms the xacro → launch integration is working. The serial port errors are normal without VESCs.

### 5.3 Verify robot_description Parameter

```bash
# While robot_state_publisher is running:
ros2 param get /robot_state_publisher robot_description | head -20
```

Should output valid URDF XML with `<robot name="open_rover">`.

## 6. Customizing the Camera Mount

If your physical Zed X mounting position differs from the default (front cross-member center), edit the xacro:

```xml
<!-- In open_rover.urdf.xacro, find camera_mount_joint -->
<joint name="camera_mount_joint" type="fixed">
  <parent link="main_frame"/>
  <child link="camera_mount_link"/>
  <!-- Adjust xyz to match your actual mount position -->
  <origin xyz="${cross_x} 0 ${half_tube + 0.01}" rpy="0 0 0"/>
</joint>
```

- `x`: forward/back position (positive = forward)
- `y`: left/right offset (0 = centered)
- `z`: height above frame center
- `rpy`: camera tilt (e.g., pitch down for ground-looking)

After editing, rebuild `open_rover_model` and re-source.

## 7. Troubleshooting

### xacro processing fails

```
xacro: error: expected closing tag for 'robot'
```

- Check XML syntax in the xacro file
- Run `xmllint --noout open_rover.urdf.xacro` to find syntax errors

### "Package open_rover_model not found" from vesc_diff_drive launch

- `open_rover_model` must be built and sourced **before** launching `vesc_diff_drive`
- Run `colcon build --packages-select open_rover_model && source install/setup.bash` first

### Camera not visible in RViz

- Verify you launched with `use_camera=true`
- In RViz, check that the **RobotModel** display has **Visual Enabled** checked
- Check the **TF** display for `zed_camera_link` — if missing, the xacro was processed without the camera argument

### RViz shows "No transform from [zed_camera_link] to [base_link]"

- This is normal if using `robot_state_publisher` without a joint_state_publisher
- The static transforms (fixed joints) should always be available
- Add a `joint_state_publisher_gui` node if you want to interactively move the rocker joint
