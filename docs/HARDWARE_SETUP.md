# OpenRover Hardware Setup

## Bill of Materials

### Compute

| Component | Quantity | Purpose |
|-----------|----------|---------|
| AMD Kria KR260 Robotics Starter Kit | 1 | Motor control node |
| NVIDIA Jetson Orin (Developer Kit or NX) | 1 | Perception & navigation node |
| Ethernet cable (Cat5e+) | 1 | Inter-board communication |
| MicroSD / NVMe (per board) | 2 | Storage |
| USB-A to USB-C cables | 2 | VESC serial connections |

### Drive System

| Component | Quantity | Purpose |
|-----------|----------|---------|
| VESC ESC (any VESC-compatible) | 2 | Motor controllers |
| Hub motors (or geared motors) | 2 | Rear wheel drive |
| Wheels (300mm diameter, 110mm wide) | 4 | Locomotion |

### Sensors (Phase 4+)

| Component | Quantity | Purpose |
|-----------|----------|---------|
| Stereolabs Zed X camera | 1 | Stereo depth + VIO + IMU |
| Zed X Link capture card (if using Zed X) | 1 | GMSL2 to USB interface |

### Chassis

| Component | Quantity | Purpose |
|-----------|----------|---------|
| 38.5mm square steel tube | ~5m total | Frame rails, cross-members, legs |
| 2mm sheet metal | ~0.5m² | Cargo box |
| Rocker pivot bolt + bearings | 1 set | Front rocker joint |

## VESC Configuration

### Serial Port Assignment

The VESC controllers must be connected to specific USB ports on the KR260:

| Motor | Serial Device | VESC ID | Direction |
|-------|--------------|---------|-----------|
| Left rear wheel | `/dev/ttyACM0` | 100 | Positive = forward |
| Right rear wheel | `/dev/ttyACM1` | 200 | Positive = forward |

### VESC Tool Settings

Before first use, configure each VESC using the [VESC Tool](https://vesc-project.com/vesc_tool):

1. **Set VESC ID:** Motor Settings > General > Controller ID
   - Left motor: `100`
   - Right motor: `200`

2. **Set App to UART:** App Settings > General > App to Use → `UART`

3. **UART Baud Rate:** App Settings > UART > Baudrate → `115200`

4. **Motor Parameters:** Set appropriate current limits, ERPM limits, etc. for your specific motors

### Persistent Device Names (udev rules)

USB serial devices can swap between `ttyACM0` and `ttyACM1` on reboot. Create udev rules for stable naming:

```bash
# Find VESC serial numbers
udevadm info -a /dev/ttyACM0 | grep serial

# Create /etc/udev/rules.d/99-vesc.rules
SUBSYSTEM=="tty", ATTRS{serial}=="<LEFT_SERIAL>", SYMLINK+="vesc_left"
SUBSYSTEM=="tty", ATTRS{serial}=="<RIGHT_SERIAL>", SYMLINK+="vesc_right"
```

Then update `.env`:
```
VESC_LEFT_PORT=/dev/vesc_left
VESC_RIGHT_PORT=/dev/vesc_right
```

And update the URDF `<param name="port">` values to match.

## Zed X Camera Setup (Phase 4)

### Mounting

The Zed X mounts on the front cross-member of the main frame, forward-facing:
- Position: Top of front cross-member, centered (Y=0)
- Orientation: Lens pointing in robot's +X direction
- Height above ground: approximately 300mm (frame top + cross-member)

### Jetson Connection

1. Zed X connects via GMSL2 to the Zed X Link capture card
2. Zed X Link connects via USB 3.0 to Jetson Orin
3. Install Zed SDK on the Jetson (included in `Dockerfile.jetson`)

## Power System

Design your power distribution to:
- Power both VESCs from the main battery (match voltage to your motors)
- Power KR260 via its barrel jack (12V) or USB-C PD
- Power Jetson Orin via its barrel jack (9-20V depending on model)
- Consider a DC-DC converter or BEC for regulated compute power from the main battery

## Assembly Notes

1. **Frame construction:** Weld or bolt the 6-piece frame (2 side rails, 2 cross-members, 2 back legs)
2. **Sheet metal box:** Weld to inside of frame for electronics/battery storage
3. **Rocker assembly:** 3-piece welded unit (pivot bar + 2 legs), bolts to front cross-member with pivot bearing
4. **Wheel mounting:** Back wheels on main_frame back legs, front wheels on rocker legs, 28mm above leg bottom
5. **Electronics:** Mount KR260 and Jetson Orin in the sheet metal box, route USB cables to VESCs
