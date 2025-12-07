"""Configuration loader for YAML config files."""

import os
import sys
from typing import Dict, Any, Optional
import yaml


def load_config(config_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Load configuration from YAML file.
    
    Args:
        config_path: Path to config.yaml file. If None, uses default location.
        
    Returns:
        Dictionary containing all configuration parameters
        
    Raises:
        SystemExit: If config file cannot be loaded or parsed
    """
    if config_path is None:
        # Default to config.yaml in the same directory as loader.py (integration/config/)
        script_dir = os.path.dirname(os.path.abspath(__file__))
        config_path = os.path.join(script_dir, "config.yaml")
    
    try:
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
        
        if config is None:
            raise ValueError("Config file is empty or invalid")
        
        return config
    except FileNotFoundError:
        print(f"ERROR: Config file not found: {config_path}")
        print("Please create config.yaml file or specify correct path.")
        sys.exit(1)
    except yaml.YAMLError as e:
        print(f"ERROR: Failed to parse YAML config file: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"ERROR: Failed to load config file: {e}")
        sys.exit(1)


def get_module_enabled_flag(config: Dict[str, Any], enabled_flag: str) -> bool:
    """
    Get the enabled status for a module based on its enabled_flag reference.
    
    Args:
        config: Configuration dictionary
        enabled_flag: Flag name (e.g., "run_mavros", "run_vision_feedback")
        
    Returns:
        True if module is enabled, False otherwise
    """
    # Check launch file flags first
    launch_files = config.get("modules", {}).get("launch_files", {})
    if enabled_flag in launch_files:
        return launch_files[enabled_flag]
    
    # Check ROS node flags
    ros_nodes = config.get("modules", {}).get("ros_nodes", {})
    if enabled_flag in ros_nodes:
        return ros_nodes[enabled_flag]
    
    return False

