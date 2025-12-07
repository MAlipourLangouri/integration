"""ROS log monitoring via rosout topic."""

import time
import threading
from typing import Dict, Any, Optional
from ..config.settings import config
from ..core.state import SystemState
from ..modules.identifier import get_monitoring_config
from ..modules.monitor import (
    update_module_error_count,
    update_module_health_status,
    should_monitor_module
)


class ROSOutMonitor:
    """Monitors ROS rosout topic for error messages."""
    
    def __init__(self, system_state: SystemState):
        """
        Initialize ROS out monitor.
        
        Args:
            system_state: System state instance
        """
        self.system_state = system_state
        self._thread: Optional[threading.Thread] = None
        self._running = False
    
    def start(self) -> None:
        """Start monitoring in a separate thread."""
        if self._thread is None or not self._thread.is_alive():
            self._running = True
            self._thread = threading.Thread(target=self._monitor, daemon=True)
            self._thread.start()
    
    def stop(self) -> None:
        """Stop monitoring."""
        self._running = False
    
    def _monitor(self) -> None:
        """Monitor ROS rosout topic for error messages."""
        try:
            import rospy
            from rosgraph_msgs.msg import Log
            
            # Wait for ROS master to be ready
            time.sleep(5)
            
            # Check if ROS master is running
            try:
                rospy.get_master().getSystemState()
            except:
                return
            
            # Initialize ROS node
            rospy.init_node('system_health_monitor', anonymous=True, disable_signals=True)
            
            def log_callback(msg):
                try:
                    msg_text = msg.msg
                    msg_level = msg.level
                    
                    # Map ROS log levels to strings
                    level_map = {
                        Log.DEBUG: "DEBUG",
                        Log.INFO: "INFO",
                        Log.WARN: "WARN",
                        Log.ERROR: "ERROR",
                        Log.FATAL: "FATAL"
                    }
                    msg_level_str = level_map.get(msg_level, "UNKNOWN")
                    
                    # Get modules to monitor
                    with self.system_state.health_lock:
                        modules_copy = [
                            m for m in self.system_state.launched_modules.copy()
                            if should_monitor_module(m)
                        ]
                    
                    for module in modules_copy:
                        module_name = module["name"]
                        
                        # Get monitoring config
                        monitoring_config = get_monitoring_config(module)
                        if not monitoring_config:
                            continue
                        
                        # Check log level
                        monitor_levels = monitoring_config.get("monitor_levels", ["ERROR"])
                        if msg_level_str not in monitor_levels:
                            continue
                        
                        # Check reconnect messages first (before error checking)
                        if self._check_reconnect(msg, module, monitoring_config, module_name):
                            continue
                        
                        # Check error messages
                        self._check_errors(msg_text, module, monitoring_config, module_name)
                        
                except Exception:
                    pass
            
            rospy.Subscriber('/rosout', Log, log_callback, queue_size=100)
            rospy.spin()
            
        except ImportError:
            pass
        except Exception:
            if config.debug_mode:
                from ..core.output import output_manager
                from ..core.enums import LogLevel
                output_manager.print_message(
                    "ROS log monitoring error",
                    LogLevel.DEBUG
                )
    
    def _check_reconnect(
        self,
        msg,
        module: Dict[str, Any],
        monitoring_config: Dict[str, Any],
        module_name: str
    ) -> bool:
        """Check for reconnect messages. Returns True if reconnect found."""
        from rosgraph_msgs.msg import Log
        
        reconnect_messages = monitoring_config.get("reconnect_messages", [])
        reconnect_keywords = monitoring_config.get("reconnect_keywords", [])
        
        if reconnect_messages and msg.level == Log.INFO:
            msg_text_lower = msg.msg.lower()
            for reconnect_msg in reconnect_messages:
                if reconnect_msg.lower() in msg_text_lower:
                    if reconnect_keywords:
                        if any(kw.lower() in msg_text_lower for kw in reconnect_keywords):
                            self._handle_reconnect(module, module_name)
                            return True
                    else:
                        self._handle_reconnect(module, module_name)
                        return True
        return False
    
    def _handle_reconnect(self, module: Dict[str, Any], module_name: str) -> None:
        """Handle module reconnection."""
        with self.system_state.health_lock:
            if module_name in self.system_state.module_error_counts:
                self.system_state.module_error_counts[module_name] = {}
            self.system_state.module_health_status[module_name] = "healthy"
        
        # Update launch attempts
        for attempt in self.system_state.launch_attempts:
            if attempt.get("name") == module_name:
                attempt["health_status"] = "healthy"
                if attempt.get("status") == "failed":
                    attempt["status"] = "success"
                break
        
        update_module_health_status(module, "healthy")
    
    def _check_errors(
        self,
        msg_text: str,
        module: Dict[str, Any],
        monitoring_config: Dict[str, Any],
        module_name: str
    ) -> None:
        """Check for error messages."""
        error_messages = monitoring_config.get("error_messages", [])
        error_threshold = monitoring_config.get("error_threshold", 1)
        error_requires_both = monitoring_config.get("error_requires_both", False)
        
        if not error_messages:
            return
        
        msg_text_lower = msg_text.lower()
        
        # For camera: check if this is a camera-related error
        # Camera errors can be: "Device Disconnected. Reconnecting..." or "Frequent disconnections detected"
        is_camera_module = (
            "camera" in module_name.lower() or 
            "camera" in module.get("description", "").lower() or
            "rx0m2" in module_name.lower()
        )
        
        # Handle error_requires_both case first (matches v4's exact logic)
        if error_requires_both:
            # For vision: both error messages must be present in the log message
            # Check if all error messages are found in the log text (matches v4 line 1617-1621)
            all_found = True
            for err in error_messages:
                err_lower = err.lower()
                # Check if error message is in the log (case-insensitive)
                if err_lower not in msg_text_lower:
                    # For messages with emojis/special chars, check text content
                    # Extract alphanumeric words and check if they're all present
                    import re
                    # Get all words from error message (alphanumeric only)
                    err_words = re.findall(r'\b\w+\b', err_lower)
                    msg_words = re.findall(r'\b\w+\b', msg_text_lower)
                    
                    # Check if all significant words from error message are in log message
                    # Filter out very short words (length <= 2) as they're not meaningful
                    significant_words = [w for w in err_words if len(w) > 2]
                    if significant_words and all(w in msg_text_lower for w in significant_words):
                        # All significant words found - continue checking next error message
                        continue
                    else:
                        all_found = False
                        break
            
            if all_found:
                # All error messages found - update error count for first message (matches v4)
                # v4 loops through error_messages and breaks after first match
                error_key = error_messages[0] if error_messages else ""
                update_module_error_count(module_name, error_key)
                
                with self.system_state.health_lock:
                    error_counts = self.system_state.module_error_counts.get(module_name, {})
                    count = error_counts.get(error_key, 0)
                
                if count >= error_threshold:
                    update_module_health_status(module, "failed")
                elif count >= error_threshold // 2:
                    update_module_health_status(module, "degraded")
            return  # Done for error_requires_both case
        
        # Handle individual error messages (not error_requires_both)
        for error_msg in error_messages:
            error_msg_lower = error_msg.lower()
            is_valid_error = False
            
            # Simple substring match
            is_valid_error = error_msg_lower in msg_text_lower
            
            # Special handling for camera: "Device Disconnected. Reconnecting..." 
            # might appear with additional text, so check for key parts
            if is_camera_module and not is_valid_error:
                if "device disconnected" in error_msg_lower and "reconnecting" in error_msg_lower:
                    # Check if both key parts are in the message
                    if "device disconnected" in msg_text_lower and "reconnecting" in msg_text_lower:
                        is_valid_error = True
                elif "frequent disconnections" in error_msg_lower:
                    # Check for "frequent disconnections" substring
                    if "frequent disconnections" in msg_text_lower:
                        is_valid_error = True
            
            if is_valid_error:
                update_module_error_count(module_name, error_msg)
                
                with self.system_state.health_lock:
                    error_counts = self.system_state.module_error_counts.get(module_name, {})
                    count = error_counts.get(error_msg, 0)
                
                if count >= error_threshold:
                    update_module_health_status(module, "failed")
                elif count >= error_threshold // 2:
                    update_module_health_status(module, "degraded")
                break

