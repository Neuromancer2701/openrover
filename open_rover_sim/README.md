# open_rover_sim

Gazebo Harmonic simulation for the OpenRover differential-drive rover.

## Building

```bash
# open_rover_model must be built first
colcon build --packages-select open_rover_model
colcon build --packages-select open_rover_sim
source install/setup.bash
```

## Launching

```bash
ros2 launch open_rover_sim sim.launch.py
```

Spawns the rover in a 50m x 50m outdoor world with obstacles for SLAM and navigation testing.

## Driving

```bash
# In a second terminal
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

## What's Simulated

- Differential drive (back wheels, matching real VESC-driven wheels)
- All joint states (4 wheels + rocker)
- Zed X camera: depth (0.3-15m) and RGB at 1280x720, 15fps
- Zed X IMU at 200Hz
- Odometry and TF

## Configuration

| File | Purpose |
|------|---------|
| `worlds/outdoor.sdf` | Gazebo world: ground plane + obstacles |
| `config/gz_bridge.yaml` | Gazebo ↔ ROS 2 topic mapping |
| `launch/sim.launch.py` | Launch file orchestrating all nodes |

## Dependencies

- `open_rover_model` — robot xacro (single source of truth)
- `ros_gz_sim` — Gazebo Harmonic ROS 2 integration
- `ros_gz_bridge` — topic bridging
- `ros_gz_image` — image transport bridging
