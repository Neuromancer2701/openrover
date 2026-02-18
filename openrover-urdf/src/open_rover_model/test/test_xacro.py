"""Xacro validation tests for open_rover.urdf.xacro.

Verifies that all xacro argument combinations produce valid URDF
with the expected links, joints, and conditional blocks.
"""

import os
import xml.etree.ElementTree as ET

import pytest
import xacro


XACRO_FILE = os.path.join(
    os.path.dirname(__file__), '..', 'urdf', 'open_rover.urdf.xacro'
)


def process_xacro(**mappings):
    """Process xacro with given mappings and return parsed ElementTree root."""
    xml_str = xacro.process_file(XACRO_FILE, mappings=mappings).toxml()
    return ET.fromstring(xml_str)


def get_link_names(root):
    return {link.get('name') for link in root.findall('.//link')}


def get_joint_names(root):
    return {joint.get('name') for joint in root.findall('.//joint')}


# ── Base configuration (all flags false) ──────────────────────────

class TestXacroBase:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.root = process_xacro(
            use_ros2_control='false',
            use_camera='false',
            use_sim='false',
        )
        self.links = get_link_names(self.root)
        self.joints = get_joint_names(self.root)

    def test_base_links_exist(self):
        expected = {
            'base_link',
            'main_frame',
            'front_rocker_link',
            'back_left_wheel_link',
            'back_right_wheel_link',
            'front_left_wheel_link',
            'front_right_wheel_link',
        }
        assert expected.issubset(self.links)

    def test_exactly_seven_links(self):
        assert len(self.links) == 7

    def test_no_ros2_control(self):
        ros2_control = self.root.findall('.//ros2_control')
        assert len(ros2_control) == 0

    def test_no_gazebo_plugins(self):
        gazebo = self.root.findall('.//gazebo')
        assert len(gazebo) == 0

    def test_no_camera_links(self):
        assert 'zed_camera_link' not in self.links
        assert 'camera_mount_link' not in self.links

    def test_wheel_joints_continuous(self):
        for joint in self.root.findall('.//joint'):
            if 'wheel' in joint.get('name', ''):
                assert joint.get('type') == 'continuous'

    def test_rocker_joint_revolute(self):
        for joint in self.root.findall('.//joint'):
            if joint.get('name') == 'front_rocker_joint':
                assert joint.get('type') == 'revolute'


# ── ros2_control configuration ────────────────────────────────────

class TestXacroRos2Control:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.root = process_xacro(
            use_ros2_control='true',
            use_camera='false',
            use_sim='false',
        )

    def test_vesc_hardware_interfaces(self):
        ros2_control = self.root.findall('.//ros2_control')
        assert len(ros2_control) == 2
        names = {rc.get('name') for rc in ros2_control}
        assert 'VescLeftHardwareInterface' in names
        assert 'VescRightHardwareInterface' in names

    def test_vesc_default_ports(self):
        for rc in self.root.findall('.//ros2_control'):
            for param in rc.findall('.//param'):
                if param.get('name') == 'port':
                    assert param.text in ('/dev/ttyACM0', '/dev/ttyACM1')

    def test_custom_ports(self):
        root = process_xacro(
            use_ros2_control='true',
            use_camera='false',
            use_sim='false',
            vesc_left_port='/dev/vesc_left',
            vesc_right_port='/dev/vesc_right',
        )
        ports = []
        for param in root.findall('.//ros2_control//param'):
            if param.get('name') == 'port':
                ports.append(param.text)
        assert '/dev/vesc_left' in ports
        assert '/dev/vesc_right' in ports

    def test_velocity_command_interfaces(self):
        for joint in self.root.findall('.//ros2_control//joint'):
            cmd = joint.find('command_interface')
            assert cmd is not None
            assert cmd.get('name') == 'velocity'


# ── Camera configuration ──────────────────────────────────────────

class TestXacroCamera:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.root = process_xacro(
            use_ros2_control='false',
            use_camera='true',
            use_sim='false',
        )
        self.links = get_link_names(self.root)

    def test_camera_links_exist(self):
        expected = {
            'camera_mount_link',
            'zed_camera_link',
            'zed_camera_optical_frame',
            'zed_imu_link',
        }
        assert expected.issubset(self.links)

    def test_total_link_count(self):
        # 7 base + 4 camera = 11
        assert len(self.links) == 11


# ── Simulation configuration ─────────────────────────────────────

class TestXacroSim:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.root = process_xacro(
            use_ros2_control='false',
            use_camera='true',
            use_sim='true',
        )

    def test_diff_drive_plugin(self):
        plugins = self.root.findall('.//gazebo/plugin')
        plugin_names = [p.get('name') for p in plugins]
        assert 'gz::sim::systems::DiffDrive' in plugin_names

    def test_joint_state_publisher_plugin(self):
        plugins = self.root.findall('.//gazebo/plugin')
        plugin_names = [p.get('name') for p in plugins]
        assert 'gz::sim::systems::JointStatePublisher' in plugin_names

    def test_depth_camera_sensor(self):
        sensors = self.root.findall('.//gazebo//sensor')
        sensor_names = [s.get('name') for s in sensors]
        assert 'zed_depth_camera' in sensor_names

    def test_rgb_camera_sensor(self):
        sensors = self.root.findall('.//gazebo//sensor')
        sensor_names = [s.get('name') for s in sensors]
        assert 'zed_rgb_camera' in sensor_names

    def test_imu_sensor(self):
        sensors = self.root.findall('.//gazebo//sensor')
        sensor_names = [s.get('name') for s in sensors]
        assert 'zed_imu' in sensor_names

    def test_gazebo_materials(self):
        # Should have gazebo material blocks for frame and rocker
        gazebo_refs = [g.get('reference') for g in self.root.findall('.//gazebo') if g.get('reference')]
        assert 'main_frame' in gazebo_refs
        assert 'front_rocker_link' in gazebo_refs


# ── Link name consistency ─────────────────────────────────────────

class TestLinkNames:
    def test_all_seven_base_link_names(self):
        root = process_xacro(
            use_ros2_control='false',
            use_camera='false',
            use_sim='false',
        )
        links = get_link_names(root)
        assert links == {
            'base_link',
            'main_frame',
            'front_rocker_link',
            'back_left_wheel_link',
            'back_right_wheel_link',
            'front_left_wheel_link',
            'front_right_wheel_link',
        }
