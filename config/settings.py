"""Configuration settings loaded from YAML config file."""

from dataclasses import dataclass
from typing import Dict, Any, List, Callable
from .loader import load_config, get_module_enabled_flag


# Load configuration from YAML file
_config_data = load_config()


@dataclass
class Config:
    """Central configuration class - loads parameters from config.yaml"""
    
    # Error Handling Control
    enable_error_checking: bool = True
    stop_on_any_failure: bool = True
    stop_on_critical_failure: bool = True
    continue_on_non_critical_failure: bool = False
    auto_cleanup_failed_processes: bool = True
    
    # Module Selection - Launch Files
    run_mavros: bool = True
    run_camera: bool = True
    run_lidar: bool = True
    run_ultrasonic: bool = False
    
    # Module Selection - ROS Nodes
    run_vision_feedback: bool = True
    run_gps_healthy: bool = True
    run_battery_monitor: bool = False
    
    # System Paths
    ros_setup_script: str = "/home/px4vision/catkin_ws/devel/setup.bash"
    log_directory: str = "/home/px4vision/logs"
    log_file_prefix: str = "system_start"
    
    # Retry Settings
    module_retry_attempts: int = 3
    retry_delay_seconds: int = 5
    node_startup_verification_time: int = 2
    
    # Monitoring Settings
    health_check_interval: int = 5
    shutdown_timeout: int = 5
    force_kill_timeout: int = 3
    
    # Display Settings
    message_border_width: int = 80
    message_border_char: str = "="
    enable_colored_output: bool = True
    verbose_logging: bool = False
    debug_mode: bool = False
    show_module_separator: bool = True
    module_separator_char: str = "━"
    module_separator_width: int = 80
    
    # Health Check Settings
    enable_standardized_health_check: bool = True
    health_message_timeout: int = 10
    
    # Monitoring Patterns
    monitoring_patterns: Dict[str, Any] = None
    
    # Launch Files Configuration
    launch_files: List[Dict[str, Any]] = None
    
    # ROS Nodes Configuration
    ros_nodes: List[Dict[str, Any]] = None
    
    def __post_init__(self):
        """Load values from config file after initialization."""
        # Error Handling
        error_handling = _config_data.get("error_handling", {})
        self.enable_error_checking = error_handling.get("enable_error_checking", True)
        self.stop_on_any_failure = error_handling.get("stop_on_any_failure", True)
        self.stop_on_critical_failure = error_handling.get("stop_on_critical_failure", True)
        self.continue_on_non_critical_failure = error_handling.get("continue_on_non_critical_failure", False)
        self.auto_cleanup_failed_processes = error_handling.get("auto_cleanup_failed_processes", True)
        
        # Module Selection
        modules = _config_data.get("modules", {})
        launch_files_flags = modules.get("launch_files", {})
        ros_nodes_flags = modules.get("ros_nodes", {})
        
        self.run_mavros = launch_files_flags.get("run_mavros", True)
        self.run_camera = launch_files_flags.get("run_camera", True)
        self.run_lidar = launch_files_flags.get("run_lidar", True)
        self.run_ultrasonic = launch_files_flags.get("run_ultrasonic", False)
        
        self.run_vision_feedback = ros_nodes_flags.get("run_vision_feedback", True)
        self.run_gps_healthy = ros_nodes_flags.get("run_gps_healthy", True)
        self.run_battery_monitor = ros_nodes_flags.get("run_battery_monitor", False)
        
        # System Paths
        paths = _config_data.get("paths", {})
        self.ros_setup_script = paths.get("ros_setup_script", "/home/px4vision/catkin_ws/devel/setup.bash")
        self.log_directory = paths.get("log_directory", "/home/px4vision/logs")
        self.log_file_prefix = paths.get("log_file_prefix", "system_start")
        
        # Retry Settings
        retry = _config_data.get("retry", {})
        self.module_retry_attempts = retry.get("module_retry_attempts", 3)
        self.retry_delay_seconds = retry.get("retry_delay_seconds", 5)
        self.node_startup_verification_time = retry.get("node_startup_verification_time", 2)
        
        # Monitoring Settings
        monitoring = _config_data.get("monitoring", {})
        self.health_check_interval = monitoring.get("health_check_interval", 5)
        self.shutdown_timeout = monitoring.get("shutdown_timeout", 5)
        self.force_kill_timeout = monitoring.get("force_kill_timeout", 3)
        
        # Display Settings
        display = _config_data.get("display", {})
        self.message_border_width = display.get("message_border_width", 80)
        self.message_border_char = display.get("message_border_char", "=")
        self.enable_colored_output = display.get("enable_colored_output", True)
        self.verbose_logging = display.get("verbose_logging", False)
        self.debug_mode = display.get("debug_mode", False)
        self.show_module_separator = display.get("show_module_separator", True)
        self.module_separator_char = display.get("module_separator_char", "━")
        self.module_separator_width = display.get("module_separator_width", 80)
        
        # Health Check Settings
        health_check = _config_data.get("health_check", {})
        self.enable_standardized_health_check = health_check.get("enable_standardized_health_check", True)
        self.health_message_timeout = health_check.get("health_message_timeout", 10)
        
        # Monitoring Patterns
        self.monitoring_patterns = _config_data.get("monitoring_patterns", {})
        
        # Launch Files Configuration
        self.launch_files = []
        for launch_file in _config_data.get("launch_files", []):
            enabled_flag = launch_file.get("enabled_flag", "")
            self.launch_files.append({
                "package": launch_file.get("package", ""),
                "launch_file": launch_file.get("launch_file", ""),
                "delay": launch_file.get("delay", 5),
                "description": launch_file.get("description", ""),
                "critical": launch_file.get("critical", False),
                "enabled": lambda flag=enabled_flag: get_module_enabled_flag(_config_data, flag),
                "verify_messages": launch_file.get("verify_messages") or [],
                "error_messages": launch_file.get("error_messages"),
                "verify_timeout": launch_file.get("verify_timeout", 30)
            })
        
        # ROS Nodes Configuration
        self.ros_nodes = []
        for ros_node in _config_data.get("ros_nodes", []):
            enabled_flag = ros_node.get("enabled_flag", "")
            self.ros_nodes.append({
                "package": ros_node.get("package", ""),
                "node_script": ros_node.get("node_script", ""),
                "delay": ros_node.get("delay", 5),
                "description": ros_node.get("description", ""),
                "critical": ros_node.get("critical", False),
                "enabled": lambda flag=enabled_flag: get_module_enabled_flag(_config_data, flag),
                "module_name": ros_node.get("module_name", None),
                "verify_messages": ros_node.get("verify_messages") or [],
                "error_messages": ros_node.get("error_messages"),
                "verify_timeout": ros_node.get("verify_timeout", 30)
            })


# Create singleton instance
config = Config()

