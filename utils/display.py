"""Display and formatting utilities."""

from datetime import datetime
from typing import Optional
from ..config.settings import config
from ..core.output import output_manager
from ..core.enums import LogLevel
from ..core.state import SystemState


def print_header(title: str) -> None:
    """
    Print a formatted section header.
    Suppressed - only module status messages are shown (matches v4).
    
    Args:
        title: Header title text
    """
    # Suppress header output - only module status messages are shown
    pass


def print_module_separator(module_number: int, total_modules: int, 
                          module_name: str, module_type: str) -> None:
    """
    Print a prominent separator before launching each module.
    Suppressed - only module status messages are shown (matches v4).
    
    Args:
        module_number: Current module number (1-indexed)
        total_modules: Total number of modules
        module_name: Name of the module being launched
        module_type: Type of module (e.g., "LAUNCH FILE" or "ROS NODE")
    """
    # Suppress separator output - only module status messages are shown
    pass


def print_system_info(system_state: SystemState) -> None:
    """Display system configuration and startup information (matches v4 exactly)"""
    print_header("SYSTEM STARTUP INITIATED")
    output_manager.print_message("PX4 Vision Autonomous Drone System", LogLevel.INFO)
    output_manager.print_message(
        f"Start Time: {system_state.start_time.strftime('%Y-%m-%d %H:%M:%S')}", 
        LogLevel.INFO
    )
    output_manager.print_message(f"Log Directory: {config.log_directory}", LogLevel.INFO)
    output_manager._print_colored("", LogLevel.INFO)  # Empty line
    
    # Calculate enabled modules
    enabled_launch = sum(1 for item in config.launch_files if item["enabled"]())
    enabled_nodes = sum(1 for item in config.ros_nodes if item["enabled"]())
    total_enabled = enabled_launch + enabled_nodes
    total_available = len(config.launch_files) + len(config.ros_nodes)
    
    output_manager.print_message("Module Configuration:", LogLevel.INFO)
    output_manager.print_message(
        f"  • Launch Files: {enabled_launch}/{len(config.launch_files)} enabled", 
        LogLevel.INFO
    )
    output_manager.print_message(
        f"  • ROS Nodes: {enabled_nodes}/{len(config.ros_nodes)} enabled", 
        LogLevel.INFO
    )
    output_manager.print_message(
        f"  • Total Modules: {total_enabled}/{total_available} enabled", 
        LogLevel.SUCCESS if total_enabled == total_available else LogLevel.WARNING
    )
    output_manager._print_colored("", LogLevel.INFO)  # Empty line
    
    # Show which modules are disabled (if any)
    disabled_launch = [item['launch_file'] for item in config.launch_files if not item["enabled"]()]
    disabled_nodes = [f"{item['package']}/{item['node_script']}" for item in config.ros_nodes if not item["enabled"]()]
    
    if disabled_launch or disabled_nodes:
        output_manager.print_message("Disabled Modules:", LogLevel.WARNING)
        for module in disabled_launch:
            output_manager.print_message(f"  - {module}", LogLevel.WARNING)
        for node in disabled_nodes:
            output_manager.print_message(f"  - {node}", LogLevel.WARNING)
        output_manager._print_colored("", LogLevel.INFO)  # Empty line
    
    output_manager.print_message("Execution Settings:", LogLevel.INFO)
    output_manager.print_message(f"  • Retry Attempts: {config.module_retry_attempts}", LogLevel.INFO)
    output_manager.print_message(f"  • Retry Delay: {config.retry_delay_seconds}s", LogLevel.INFO)
    output_manager.print_message(
        f"  • Health Check Interval: {config.health_check_interval}s", 
        LogLevel.INFO
    )
    output_manager.print_message(
        f"  • Debug Mode: {'ENABLED' if config.debug_mode else 'DISABLED'}", 
        LogLevel.INFO if config.debug_mode else LogLevel.SUCCESS
    )
    if not config.debug_mode:
        output_manager.print_message("    (Module terminal logs are suppressed)", LogLevel.INFO)
    output_manager._print_colored("", LogLevel.INFO)  # Empty line
    
    output_manager.print_message("Error Handling:", LogLevel.INFO)
    
    # Show error checking status prominently
    if config.enable_error_checking:
        output_manager.print_message("  • Error Checking: ENABLED", LogLevel.SUCCESS)
        if config.stop_on_any_failure:
            output_manager.print_message("  • Mode: STRICT (Stop on ANY failure)", LogLevel.WARNING)
        else:
            output_manager.print_message("  • Mode: FLEXIBLE (Continue on non-critical failures)", LogLevel.INFO)
        output_manager.print_message(
            f"  • Stop on Critical Failure: {'YES' if config.stop_on_critical_failure else 'NO'}", 
            LogLevel.INFO
        )
        output_manager.print_message(
            f"  • Continue on Non-Critical: {'YES' if config.continue_on_non_critical_failure else 'NO'}", 
            LogLevel.INFO
        )
    else:
        output_manager.print_message("  • Error Checking: DISABLED", LogLevel.WARNING)
        output_manager.print_message("  • Mode: IGNORE ALL ERRORS (Continue no matter what)", LogLevel.WARNING)
        output_manager.print_message("  WARNING: System will continue launching even if modules fail!", LogLevel.WARNING)
    output_manager._print_colored("", LogLevel.INFO)  # Empty line


def print_summary(system_state: SystemState) -> None:
    """Display system startup summary (matches v4 exactly)"""
    elapsed_time = (datetime.now() - system_state.start_time).total_seconds()
    
    print_header("STARTUP SUMMARY")
    output_manager.print_message(
        f"Total Modules Launched: {len(system_state.launched_modules)}", 
        LogLevel.INFO
    )
    output_manager.print_message(
        f"Elapsed Time: {elapsed_time:.1f} seconds", 
        LogLevel.INFO
    )
    output_manager._print_colored("", LogLevel.INFO)  # Empty line
    
    # Print simple module status list
    output_manager.print_message("Module Status:", LogLevel.INFO)
    output_manager._print_colored("", LogLevel.INFO)  # Empty line
    
    # Get all launch attempts and sort by type and name
    all_attempts = sorted(system_state.launch_attempts, 
                        key=lambda x: (x.get('type', ''), x.get('name', '')))
    
    for attempt in all_attempts:
        module_name = attempt.get('name', 'Unknown')
        status = attempt.get('status', 'unknown')
        
        # Get display name for the module
        description = attempt.get('description', '')
        attempt_type = attempt.get('type', '')
        # Import from monitor module (has the correct v4 logic)
        from ..modules.monitor import get_module_display_name
        if attempt_type == 'Launch File':
            display_name = get_module_display_name(description, module_name)
        else:
            display_name = get_module_display_name(description)
        
        # Only show READY or FAILED status (suppress SKIPPED, DEGRADED, UNKNOWN, HEALTHY)
        if status == 'failed':
            # Show FAILED status
            output_manager.print_message(f"{display_name} : FAILED", LogLevel.ERROR)
        elif status == 'success':
            # Show READY status
            output_manager.print_message(f"{display_name} : READY", LogLevel.SUCCESS)
        # Skip all other statuses (SKIPPED, DEGRADED, UNKNOWN) - don't show them


def display_health_status(system_state: SystemState, show_separator: bool = False) -> None:
    """
    Display current health status of all modules.
    Only shows module status in format: <Module Name> READY or <Module Name> FAILED
    Matches v4 exactly.
    
    Args:
        system_state: System state instance
        show_separator: If True, show separator line before status list (for real-time monitoring)
    """
    # Show separator if requested (for real-time monitoring loops)
    if show_separator:
        output_manager.print_message("-----------", LogLevel.INFO)
    
    # Get all modules from launch_attempts (includes both launched and skipped)
    for attempt in system_state.launch_attempts:
        module_name = attempt.get('name', 'Unknown')
        original_status = attempt.get('status', 'unknown')
        health_status = attempt.get('health_status', original_status)
        description = attempt.get('description', '')
        attempt_type = attempt.get('type', '')
        
        # Get display name
        from ..modules.monitor import get_module_display_name
        if attempt_type == 'Launch File':
            display_name = get_module_display_name(description, module_name)
        else:
            display_name = get_module_display_name(description)
        
        # Only show READY or FAILED status (suppress SKIPPED, DEGRADED, UNKNOWN, HEALTHY)
        if health_status == 'failed' or original_status == 'failed':
            # Show FAILED status
            output_manager.print_message(f"{display_name} : FAILED", LogLevel.ERROR)
        elif (health_status == 'success' or original_status == 'success' or 
              health_status == 'healthy' or original_status == 'healthy'):
            # Show READY status
            output_manager.print_message(f"{display_name} : READY", LogLevel.SUCCESS)
        # Skip all other statuses (SKIPPED, DEGRADED, UNKNOWN) - don't show them


class DisplayManager:
    """Manages display output and formatting."""
    
    @staticmethod
    def print_system_info(system_state: SystemState) -> None:
        """Print system information header."""
        print_system_info(system_state)
    
    @staticmethod
    def print_summary(system_state: SystemState) -> None:
        """Print launch summary."""
        print_summary(system_state)

