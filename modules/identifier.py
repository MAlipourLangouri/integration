"""Module identification and monitoring configuration."""

from typing import Dict, Any, Optional
from ..config.settings import config
from ..core.enums import ProcessType


def get_module_identifier(module: Dict[str, Any]) -> str:
    """
    Get a module identifier for error pattern matching.
    
    Args:
        module: Module dictionary
        
    Returns:
        Module identifier string
    """
    if module["type"] == ProcessType.LAUNCH_FILE.value:
        return module["name"]  # e.g., "jetson_lidar_start.launch"
    else:
        # For ROS nodes, try to get a meaningful identifier
        node_script = module.get("node_script", "")
        package = module.get("package", "")
        
        # Check for vision-related
        if "vision" in node_script.lower() or "vision" in package.lower():
            return "vision"
        # Check for camera-related
        if "camera" in node_script.lower() or "camera" in package.lower():
            return "camera"
        # Check for lidar-related
        if "lidar" in node_script.lower() or "lidar" in package.lower():
            return "lidar"
        # Check for mavros-related
        if "mavros" in node_script.lower() or "mavros" in package.lower():
            return "mavros"
        
        return node_script  # Fallback to node script name


def get_monitoring_config(module: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Get monitoring configuration for a module from config.yaml.
    
    Args:
        module: Module dictionary
        
    Returns:
        Monitoring config dictionary or None if not configured
    """
    module_id = get_module_identifier(module)
    module_name = module.get("name", "").lower()
    description = module.get("description", "").lower()
    
    # Try to match module to monitoring pattern keys
    monitoring_patterns = config.monitoring_patterns
    
    # Check for exact matches first
    for key, monitoring_config in monitoring_patterns.items():
        if key.lower() in module_id.lower() or key.lower() in module_name or key.lower() in description:
            return monitoring_config
    
    # Check for partial matches
    if "mavros" in module_id.lower() or "mavros" in module_name or "mavros" in description:
        return monitoring_patterns.get("mavros")
    elif "camera" in module_id.lower() or "camera" in module_name or "camera" in description:
        return monitoring_patterns.get("camera")
    elif "lidar" in module_id.lower() or "lidar" in module_name or "lidar" in description:
        return monitoring_patterns.get("lidar")
    elif "vision" in module_id.lower() or "vision" in module_name or "vision" in description:
        return monitoring_patterns.get("vision")
    
    return None

