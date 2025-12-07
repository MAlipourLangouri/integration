"""Health checking utilities."""

import time
from typing import Dict, Any, Optional
from ..core.state import SystemState
from ..core.enums import ProcessType
from ..modules.identifier import get_monitoring_config
from ..modules.monitor import update_module_health_status


class HealthChecker:
    """Checks module health status."""
    
    def __init__(self, system_state: SystemState):
        """
        Initialize health checker.
        
        Args:
            system_state: System state instance
        """
        self.system_state = system_state
    
    def check_module_health(self, module: Dict[str, Any]) -> bool:
        """
        Check if a module is healthy.
        
        Args:
            module: Module dictionary
            
        Returns:
            True if module is healthy, False otherwise
        """
        try:
            process = module.get("process")
            if process is None:
                return False
            
            process_type = module.get("type")
            
            if process_type == ProcessType.LAUNCH_FILE.value:
                return self._check_launch_file_alive(process)
            elif process_type == ProcessType.ROS_NODE.value:
                return self._check_ros_node_alive(process)
            
            return False
        except Exception:
            return False
    
    def _check_launch_file_alive(self, process) -> bool:
        """Check if launch file process is alive."""
        try:
            return process.pm.is_shutdown is False
        except Exception:
            return False
    
    def _check_ros_node_alive(self, process) -> bool:
        """Check if ROS node process is alive."""
        try:
            return process.poll() is None
        except Exception:
            return False
    
    def check_recovery(self, module: Dict[str, Any]) -> None:
        """Check if a failed module should recover."""
        module_name = module["name"]
        current_status = self.system_state.module_health_status.get(module_name, "healthy")
        
        if current_status == "failed":
            error_counts = self.system_state.module_error_counts.get(module_name, {})
            all_below_threshold = True
            
            monitoring_config = get_monitoring_config(module)
            if monitoring_config:
                error_messages = monitoring_config.get("error_messages", [])
                error_threshold = monitoring_config.get("error_threshold", 1)
                
                for error_msg in error_messages:
                    count = error_counts.get(error_msg, 0)
                    if count >= error_threshold:
                        all_below_threshold = False
                        break
            
            if all_below_threshold:
                with self.system_state.health_lock:
                    self.system_state.module_error_counts[module_name] = {}
                update_module_health_status(module, "healthy")

