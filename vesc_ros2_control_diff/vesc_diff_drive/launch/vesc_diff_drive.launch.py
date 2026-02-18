import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction, RegisterEventHandler
from launch.event_handlers import OnProcessExit
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
import xacro


def _launch_setup(context):
    """Deferred setup — runs at launch time so LaunchConfiguration values are resolved."""
    use_sim_time = LaunchConfiguration('use_sim_time').perform(context)
    vesc_left_port = LaunchConfiguration('vesc_left_port').perform(context)
    vesc_right_port = LaunchConfiguration('vesc_right_port').perform(context)

    xacro_path = os.path.join(
        get_package_share_directory('open_rover_model'),
        'urdf',
        'open_rover.urdf.xacro')

    robot_desc = xacro.process_file(
        xacro_path,
        mappings={
            'use_ros2_control': 'true',
            'use_camera': 'false',
            'vesc_left_port': vesc_left_port,
            'vesc_right_port': vesc_right_port,
        }
    ).toxml()

    controllers_path = os.path.join(
        get_package_share_directory('vesc_diff_drive'),
        'config',
        'controllers.yaml')

    robot_state_publisher_node = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        output='screen',
        parameters=[{'use_sim_time': use_sim_time == 'true', 'robot_description': robot_desc}])

    control_node = Node(
        package='controller_manager',
        executable='ros2_control_node',
        parameters=[{'robot_description': robot_desc}, controllers_path],
        output='screen')

    joint_state_broadcaster_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['joint_state_broadcaster', '--controller-manager', '/controller_manager'],
        output='screen')

    diff_drive_controller_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['diff_drive_controller', '--controller-manager', '/controller_manager'],
        output='screen')

    delayed_diff_drive_spawner = RegisterEventHandler(
        event_handler=OnProcessExit(
            target_action=joint_state_broadcaster_spawner,
            on_exit=[diff_drive_controller_spawner],
        )
    )

    return [
        robot_state_publisher_node,
        control_node,
        joint_state_broadcaster_spawner,
        delayed_diff_drive_spawner,
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='false',
            description='Use simulation (Gazebo) clock if true'),
        DeclareLaunchArgument(
            'vesc_left_port',
            default_value='/dev/ttyACM0',
            description='Serial port for left VESC'),
        DeclareLaunchArgument(
            'vesc_right_port',
            default_value='/dev/ttyACM1',
            description='Serial port for right VESC'),
        OpaqueFunction(function=_launch_setup),
    ])
