"""Module health monitoring utilities."""

from datetime import datetime
from typing import Dict, Any
from ..core.state import SystemState
from ..core.output import output_manager
from ..core.enums import LogLevel


# Global system state instance (will be injected)
_system_state: SystemState = None


def initialize_monitor(system_state: SystemState) -> None:
    """Initialize monitor with system state."""
    global _system_state
    _system_state = system_state


def update_module_error_count(module_name: str, error_pattern: str) -> None:
    """
    Update error count for a specific module and pattern.
    
    Args:
        module_name: Name of the module
        error_pattern: The error pattern that was detected
    """
    if _system_state is None:
        return
        
    with _system_state.health_lock:
        if module_name not in _system_state.module_error_counts:
            _system_state.module_error_counts[module_name] = {}
        
        if error_pattern not in _system_state.module_error_counts[module_name]:
            _system_state.module_error_counts[module_name][error_pattern] = 0
        
        _system_state.module_error_counts[module_name][error_pattern] += 1


def update_module_health_status(module: Dict[str, Any], status: str) -> None:
    """
    Update the health status of a module.
    
    Args:
        module: Module dictionary
        status: "healthy", "degraded", or "failed"
    """
    if _system_state is None:
        return
        
    module_name = module["name"]
    with _system_state.health_lock:
        old_status = _system_state.module_health_status.get(module_name, "healthy")
        _system_state.module_health_status[module_name] = status
        
        # Update launch_attempts status if changed
        for attempt in _system_state.launch_attempts:
            if attempt.get("name") == module_name:
                if status == "failed" and attempt.get("status") == "success":
                    attempt["status"] = "failed"
                    attempt["health_status"] = "failed"
                    attempt["failure_time"] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                elif status != "failed" and attempt.get("status") == "failed":
                    # Module recovered
                    attempt["status"] = "success"
                    attempt["health_status"] = status
                else:
                    attempt["health_status"] = status
                break
        
        # Only print if status changed
        if old_status != status:
            module_display_name = get_module_display_name(
                module.get("description", ""), 
                module_name
            )
            if status == "failed":
                output_manager.print_message(
                    f"⚠️  {module_display_name} : HEALTH CHECK FAILED",
                    LogLevel.ERROR
                )
            elif status == "degraded":
                output_manager.print_message(
                    f"⚠️  {module_display_name} : DEGRADED",
                    LogLevel.WARNING
                )
            elif status == "healthy" and old_status in ["failed", "degraded"]:
                output_manager.print_message(
                    f"✅ {module_display_name} : RECOVERED",
                    LogLevel.SUCCESS
                )


def should_monitor_module(module: Dict[str, Any]) -> bool:
    """
    Check if a module should be monitored for health.
    
    Args:
        module: Module dictionary
        
    Returns:
        True if module should be monitored, False otherwise
    """
    module_name = module.get("name", "").lower()
    description = module.get("description", "").lower()
    
    # Check for camera
    if "camera" in module_name or "camera" in description or "camera_module" in module_name:
        return True
    
    # Check for lidar
    if "lidar" in module_name or "lidar" in description or "jetson_lidar" in module_name:
        return True
    
    # Check for vision
    if "vision" in module_name or "vision" in description or "vision3" in module_name:
        return True
    
    # Check for MAVROS
    if "mavros" in module_name or "mavros" in description:
        return True
    
    return False


def get_module_display_name(description: str, launch_file: str = None) -> str:
    """
    Extract a clean module name from description or launch file name.
    Matches v4's exact logic.
    
    Args:
        description: Module description
        launch_file: Optional launch file name
        
    Returns:
        Clean module name (e.g., "Camera Module", "MAVROS Module")
    """
    # Try to extract from description first (matches v4 exactly)
    if "camera" in description.lower():
        return "Camera Module"
    elif "mavros" in description.lower() or "mavros" in (launch_file or "").lower():
        return "MAVROS Module"
    elif "lidar" in description.lower():
        return "LIDAR Module"
    elif "ultrasonic" in description.lower():
        return "Ultrasonic Module"
    elif "vision" in description.lower():
        return "Vision Module"
    elif "gps" in description.lower():
        return "GPS Module"
    elif "battery" in description.lower():
        return "Battery Module"
    else:
        # Fallback: use launch file name or description
        if launch_file:
            name = launch_file.replace(".launch", "").replace("_", " ").title()
            return f"{name} Module"
        return description.split()[0] + " Module" if description else "Module"

