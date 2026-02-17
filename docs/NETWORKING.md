# OpenRover Networking Guide

## Multi-Machine ROS 2 Setup

OpenRover uses two compute nodes that must discover each other over Ethernet for ROS 2 topic/service communication.

### Physical Topology

```
KR260 (eth0) ◄────── Ethernet cable ──────► (eth0) Jetson Orin
192.168.1.10                                  192.168.1.11
```

A direct Ethernet cable between the boards is sufficient. No router or switch is required (both boards will auto-negotiate with auto-MDIX). If additional devices (laptop for monitoring) are needed, use a small switch.

### DDS Configuration

**Middleware:** Cyclone DDS (`rmw_cyclonedds_cpp`)

**Why not FastDDS (default)?** FastDDS relies on multicast for discovery, which can be unreliable on point-to-point links and across Docker container network boundaries. Cyclone DDS with explicit unicast peers is deterministic.

**Config file:** `openrover-docker/cyclonedds.xml`

Both containers mount this file and set:
```bash
CYCLONEDDS_URI=file:///etc/cyclonedds.xml
RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
```

### IP Configuration

Edit `.env` at the repository root:
```
KRIA_IP=192.168.1.10
JETSON_IP=192.168.1.11
ROS_DOMAIN_ID=0
```

Both boards must use the **same `ROS_DOMAIN_ID`** (default: 0).

### Static IP Setup

On each board, configure a static IP on the Ethernet interface:

```bash
# Example using netplan (Ubuntu)
# /etc/netplan/01-ethernet.yaml
network:
  version: 2
  ethernets:
    eth0:
      addresses:
        - 192.168.1.10/24    # .10 for KR260, .11 for Orin
      routes: []              # No gateway needed for direct link
```

```bash
sudo netplan apply
```

### Verifying Connectivity

```bash
# From KR260
ping 192.168.1.11

# From Jetson
ping 192.168.1.10

# Verify ROS 2 DDS discovery (run on one board, check from the other)
# Board 1:
ros2 topic pub /test std_msgs/msg/String "data: hello" --once

# Board 2:
ros2 topic echo /test
```

### Troubleshooting

| Symptom | Check |
|---------|-------|
| `ros2 topic list` doesn't show remote topics | Verify `ROS_DOMAIN_ID` matches on both boards |
| Topics visible but no data flowing | Check `RMW_IMPLEMENTATION` is set on both |
| Intermittent discovery | Verify `cyclonedds.xml` has correct peer IPs |
| High latency (>10ms) | Check for WiFi interference, use wired only |
| Docker can't see network | Ensure `network_mode: host` in compose |

### ROS 2 Topics Across Machines

Topics published on KR260, subscribed on Jetson:
- `/odom` (nav_msgs/Odometry) — wheel odometry
- `/joint_states` (sensor_msgs/JointState) — wheel velocities
- `/tf`, `/tf_static` — robot transforms

Topics published on Jetson, subscribed on KR260:
- `/cmd_vel` (geometry_msgs/Twist) — velocity commands (from Nav2 or teleop)
