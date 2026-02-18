import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
import xacro

def generate_launch_description():

    use_sim_time = LaunchConfiguration('use_sim_time', default='false')

    xacro_path = os.path.join(
        get_package_share_directory('open_rover_model'),
        'urdf',
        'open_rover.urdf.xacro')

    # Process xacro — visualization only (no ros2_control, no camera by default)
    robot_desc = xacro.process_file(
        xacro_path,
        mappings={
            'use_ros2_control': 'false',
            'use_camera': 'false',
        }
    ).toxml()

    rviz_config = os.path.join(
        get_package_share_directory('open_rover_model'),
        'config',
        'robot.rviz')

    return LaunchDescription([
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='false',
            description='Use simulation (Gazebo) clock if true'),

        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            name='robot_state_publisher',
            output='screen',
            parameters=[{'use_sim_time': use_sim_time,
                         'robot_description': robot_desc}]),

        Node(
            package='rviz2',
            executable='rviz2',
            name='rviz2',
            output='screen',
            arguments=['-d', rviz_config]),
    ])
