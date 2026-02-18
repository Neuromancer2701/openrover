# openrover-urdf

URDF model and RViz visualization for the OpenRover differential-drive rover.

## Package: open_rover_model

Provides the robot description (links, joints, visual/collision geometry, inertial properties) and an RViz launch file for visualization without hardware.

### Building

```bash
colcon build --packages-select open_rover_model
source install/setup.bash
```

### Viewing the Robot Model

```bash
ros2 launch open_rover_model view_robot.launch.py
```

Opens RViz with the full rover model: main frame, rocker suspension, all 4 wheels.

### Xacro Model

Single source of truth: `urdf/open_rover.urdf.xacro`

| Argument | Default | Purpose |
|----------|---------|---------|
| `use_ros2_control` | `false` | Include VESC hardware interface blocks |
| `use_camera` | `false` | Include Zed X camera mount and sensor frames |
| `vesc_left_port` | `/dev/ttyACM0` | Left VESC serial device |
| `vesc_right_port` | `/dev/ttyACM1` | Right VESC serial device |

### Link/Joint Summary

| Link | Joint Type | Parent | Condition |
|------|-----------|--------|-----------|
| `base_link` | (root) | — | always |
| `main_frame` | fixed | base_link | always |
| `front_rocker_link` | revolute ±30° | base_link | always |
| `back_{left,right}_wheel_link` | continuous | main_frame | always |
| `front_{left,right}_wheel_link` | continuous | front_rocker_link | always |
| `camera_mount_link` | fixed | main_frame | `use_camera` |
| `zed_camera_link` | fixed | camera_mount_link | `use_camera` |
| `zed_camera_optical_frame` | fixed | zed_camera_link | `use_camera` |
| `zed_imu_link` | fixed | zed_camera_link | `use_camera` |

### Key Dimensions

- Frame: 760mm x 760mm square tube (38.5mm)
- Wheel radius: 0.15m, width: 0.11m
- Wheel separation: 0.7985m
- Rocker range: ±30° (passive, X-axis)
- Zed X camera: 164mm x 32mm x 37mm (conditional)

### Cross-Package Usage

The `vesc_diff_drive` package depends on `open_rover_model` and loads this xacro with `use_ros2_control=true` at launch time. There is no duplicate URDF.
