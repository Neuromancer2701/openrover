"""Launch OpenRover in Gazebo Harmonic with ros_gz_bridge."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
import xacro


def generate_launch_description():
    # Package paths
    sim_pkg = get_package_share_directory('open_rover_sim')
    model_pkg = get_package_share_directory('open_rover_model')
    ros_gz_sim_pkg = get_package_share_directory('ros_gz_sim')

    # Launch arguments
    # Note: use_camera is not a launch argument because xacro is processed at
    # Python parse time (not launch time), so LaunchConfiguration values cannot
    # be passed to xacro.process_file(). Camera is always included in sim.
    world_arg = DeclareLaunchArgument(
        'world', default_value=os.path.join(sim_pkg, 'worlds', 'outdoor.sdf'),
        description='Path to Gazebo world file')

    # Process xacro with simulation flags
    xacro_file = os.path.join(model_pkg, 'urdf', 'open_rover.urdf.xacro')
    robot_description = xacro.process_file(
        xacro_file,
        mappings={
            'use_ros2_control': 'false',
            'use_camera': 'true',
            'use_sim': 'true',
        }
    ).toxml()

    # Gazebo Harmonic server + GUI
    gz_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(ros_gz_sim_pkg, 'launch', 'gz_sim.launch.py')
        ),
        launch_arguments={
            'gz_args': [LaunchConfiguration('world'), ' -r'],
        }.items(),
    )

    # Spawn the robot into Gazebo
    gz_spawn = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=[
            '-name', 'open_rover',
            '-topic', 'robot_description',
            '-x', '0', '-y', '0', '-z', '0.7',
        ],
        output='screen',
    )

    # Robot state publisher (publishes TF from URDF)
    robot_state_pub = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        parameters=[{'robot_description': robot_description}],
        output='screen',
    )

    # ros_gz_bridge — bridges Gazebo topics to ROS 2
    bridge_config = os.path.join(sim_pkg, 'config', 'gz_bridge.yaml')
    gz_bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        parameters=[{'config_file': bridge_config}],
        output='screen',
    )

    return LaunchDescription([
        world_arg,
        gz_sim,
        robot_state_pub,
        gz_spawn,
        gz_bridge,
    ])
