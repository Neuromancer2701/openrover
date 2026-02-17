# Phase 1 Setup Guide: Motor Control & Docker Compose

This guide walks through setting up the OpenRover motor control stack on the AMD Kria KR260, from first boot to driving the wheels with keyboard teleop.

## Prerequisites

- AMD Kria KR260 Robotics Starter Kit with Ubuntu 22.04+ installed
- Two VESC motor controllers connected via USB (left on `/dev/ttyACM0`, right on `/dev/ttyACM1`)
- Docker and Docker Compose installed on the KR260
- The OpenRover repository cloned to the KR260

## 1. VESC Motor Controller Setup

Before software, each VESC must be configured using [VESC Tool](https://vesc-project.com/vesc_tool) from a desktop PC.

### 1.1 Configure VESC IDs

Connect each VESC to a PC one at a time via USB:

1. Open VESC Tool, connect to the VESC
2. Go to **App Settings > General**
3. Set **App to Use** → `UART`
4. Go to **App Settings > UART**
5. Set **Baudrate** → `115200`
6. Go to **Motor Settings > General**
7. Set **Controller ID**:
   - Left motor: `100`
   - Right motor: `200`
8. Click **Write Motor Configuration** and **Write App Configuration**
9. Repeat for the second VESC

### 1.2 Motor Tuning

In VESC Tool, also configure:
- Motor type detection (BLDC/FOC wizard)
- Current limits appropriate for your motors
- ERPM limits if needed

### 1.3 Connect VESCs to KR260

Plug both VESCs into USB ports on the KR260. Verify they appear:

```bash
ls /dev/ttyACM*
# Expected: /dev/ttyACM0  /dev/ttyACM1
```

### 1.4 Persistent Device Names (Recommended)

USB serial devices can swap on reboot. Create udev rules for stable naming:

```bash
# Find each VESC's serial number
udevadm info -a /dev/ttyACM0 | grep serial
udevadm info -a /dev/ttyACM1 | grep serial
```

Create `/etc/udev/rules.d/99-vesc.rules`:

```
SUBSYSTEM=="tty", ATTRS{serial}=="<LEFT_VESC_SERIAL>", SYMLINK+="vesc_left"
SUBSYSTEM=="tty", ATTRS{serial}=="<RIGHT_VESC_SERIAL>", SYMLINK+="vesc_right"
```

Reload and verify:

```bash
sudo udevadm control --reload-rules
sudo udevadm trigger
ls -la /dev/vesc_*
```

If using symlinks, update `.env` at the repo root:

```
VESC_LEFT_PORT=/dev/vesc_left
VESC_RIGHT_PORT=/dev/vesc_right
```

## 2. Docker Compose Setup

### 2.1 Clone the Repository

```bash
cd ~
git clone <openrover-repo-url> openrover
cd openrover
```

### 2.2 Configure Environment

Edit `.env` at the repository root:

```bash
# Set the KR260's IP address (for DDS peer discovery)
KRIA_IP=192.168.1.10

# Set the Jetson Orin's IP (even if not connected yet)
JETSON_IP=192.168.1.11

# Verify serial device paths match your hardware
VESC_LEFT_PORT=/dev/ttyACM0
VESC_RIGHT_PORT=/dev/ttyACM1

# Domain ID (must match on all machines)
ROS_DOMAIN_ID=0
```

### 2.3 Build the Kria Docker Image

```bash
docker compose --profile kria build
```

This builds `Dockerfile.kria` which:
- Starts from `ros:jazzy-ros-base`
- Installs ros2_control, ros2_controllers, xacro, Cyclone DDS
- Clones and builds `vesc_driver` from source
- Copies and builds `open_rover_model`, `vesc_diff_drive`, `open_rover_bringup`

First build takes 10-20 minutes depending on hardware.

### 2.4 Start the Motor Control Stack

**Production mode** (auto-launches the control stack):

```bash
docker compose --profile kria up
```

**Development mode** (interactive shell, source mounted for editing):

```bash
# docker-compose.override.yml is auto-loaded, giving you a shell
docker compose --profile kria up -d
docker exec -it openrover-kria bash

# Inside the container:
source /opt/ros/jazzy/setup.bash
source /ros2_ws/install/setup.bash

# If you made source changes, rebuild:
colcon build --packages-select open_rover_model && source install/setup.bash
colcon build --packages-select vesc_diff_drive open_rover_bringup && source install/setup.bash

# Launch manually:
ros2 launch vesc_diff_drive vesc_diff_drive.launch.py
```

## 3. Verifying the Control Stack

### 3.1 Check Controller Manager

In a second terminal (or `docker exec -it openrover-kria bash`):

```bash
source /opt/ros/jazzy/setup.bash
source /ros2_ws/install/setup.bash

# List loaded controllers — both should show 'active'
ros2 control list_controllers
```

Expected output:

```
joint_state_broadcaster[joint_state_broadcaster/JointStateBroadcaster] active
diff_drive_controller[diff_drive_controller/DiffDriveController]      active
```

If a controller shows `inactive` or is missing, check the launch terminal for errors.

### 3.2 Check Hardware Interfaces

```bash
ros2 control list_hardware_interfaces
```

Expected output:

```
command interfaces
  back_left_wheel_joint/velocity [available] [claimed]
  back_right_wheel_joint/velocity [available] [claimed]
state interfaces
  back_left_wheel_joint/velocity
  back_right_wheel_joint/velocity
```

### 3.3 Verify Topics

```bash
ros2 topic list
```

Key topics to look for:

```
/cmd_vel
/diff_drive_controller/odom
/joint_states
/robot_description
/tf
/tf_static
```

### 3.4 Check Odometry

```bash
ros2 topic echo /diff_drive_controller/odom --once
```

Should show an `Odometry` message with position and velocity fields (all zeros if wheels are stationary).

### 3.5 Check TF Tree

```bash
ros2 run tf2_tools view_frames
```

Expected frame chain: `odom → base_link → main_frame → back_left_wheel_link` (and other wheels).

### 3.6 Drive the Wheels

**With keyboard teleop** (full bringup):

```bash
ros2 launch open_rover_bringup open_rover.launch.py
```

This opens an xterm window with `teleop_twist_keyboard`. Use `i`, `j`, `k`, `l` keys to drive.

**With manual velocity command** (for testing without teleop):

```bash
# Forward at 0.5 m/s
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.5}, angular: {z: 0.0}}" --rate 10

# Spin in place
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.0}, angular: {z: 0.5}}" --rate 10

# Stop (Ctrl+C the pub, or send zeros)
ros2 topic pub /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.0}, angular: {z: 0.0}}" --once
```

**Safety:** The `cmd_vel_timeout: 0.5` setting means wheels stop automatically 500ms after the last command.

## 4. Troubleshooting

### VESC not detected

```
[ros2_control_node] Could not open serial port /dev/ttyACM0
```

- Verify VESCs are powered on and USB cables are connected
- Check `ls /dev/ttyACM*` inside the container
- Verify Docker has device access: check `devices:` section in `docker-compose.yml`
- If using udev symlinks, verify they exist: `ls -la /dev/vesc_*`

### Controller fails to activate

```
[spawner] Could not switch controllers
```

- Check that `position_feedback: false` is set in `controllers.yaml`
- Verify VESC IDs match: left=100, right=200
- Check controller_manager logs for interface mismatch errors

### No odometry data

- Verify `open_loop: false` in `controllers.yaml` (needs actual encoder data)
- Check that VESCs are providing velocity feedback: `ros2 topic echo /joint_states`
- If joint velocities are always 0, the VESC may need motor detection run in VESC Tool

### Wheels spin wrong direction

- Swap `VESC_LEFT_PORT` and `VESC_RIGHT_PORT` in `.env`
- Or swap the motor phase wires on the VESC

### Container can't find packages

```
PackageNotFoundError: open_rover_model
```

In dev mode, you need to build manually:

```bash
colcon build && source install/setup.bash
```

## 5. Stopping

```bash
# Stop the container
docker compose --profile kria down

# Or Ctrl+C in the terminal running docker compose up
```
