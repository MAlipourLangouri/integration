"""Camera disconnect log file monitoring."""

import os
import time
import threading
from typing import Set, Optional
from ..config.settings import config
from ..core.state import SystemState
from ..modules.identifier import get_monitoring_config
from ..modules.monitor import (
    update_module_error_count,
    update_module_health_status,
    should_monitor_module
)


class CameraLogMonitor:
    """Monitors camera disconnect log file."""
    
    def __init__(self, system_state: SystemState):
        """
        Initialize camera log monitor.
        
        Args:
            system_state: System state instance
        """
        self.system_state = system_state
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._log_path = os.path.expanduser("~/.ros/rx0m2_disconnect.log")
    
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
        """Monitor camera disconnect log file."""
        last_size = 0
        processed_timestamps: Set[str] = set()
        
        while self._running:
            try:
                if os.path.exists(self._log_path):
                    current_size = os.path.getsize(self._log_path)
                    
                    if current_size < last_size:
                        # File was truncated/reset
                        processed_timestamps.clear()
                    
                    if current_size > last_size:
                        # Read new content
                        with open(self._log_path, 'r') as f:
                            f.seek(last_size)
                            new_content = f.read()
                            
                            lines = new_content.split('\n')
                            for line in lines:
                                line = line.strip()
                                if not line or line.startswith('#'):
                                    continue
                                
                                if "event=disconnect" in line:
                                    # Extract timestamp
                                    parts = line.split('|')
                                    if len(parts) >= 1:
                                        timestamp = parts[0].strip()
                                        
                                        if timestamp in processed_timestamps:
                                            continue
                                        processed_timestamps.add(timestamp)
                                        
                                        # Find camera module and update error count
                                        self._handle_disconnect()
                    
                    last_size = current_size
                else:
                    # File doesn't exist yet
                    last_size = 0
                    processed_timestamps.clear()
                    
            except Exception:
                if config.debug_mode:
                    from ..core.output import output_manager
                    from ..core.enums import LogLevel
                    output_manager.print_message(
                        "Camera log monitoring error",
                        LogLevel.DEBUG
                    )
            
            time.sleep(1)
    
    def _handle_disconnect(self) -> None:
        """Handle camera disconnect event."""
        with self.system_state.health_lock:
            modules_copy = [
                m for m in self.system_state.launched_modules.copy()
                if should_monitor_module(m)
            ]
        
        for module in modules_copy:
            monitoring_config = get_monitoring_config(module)
            if not monitoring_config:
                continue
            
            error_messages = monitoring_config.get("error_messages", [])
            error_threshold = monitoring_config.get("error_threshold", 1)
            
            # Check all error messages that contain "disconnect" or "disconnection"
            for error_msg in error_messages:
                if "disconnect" in error_msg.lower() or "disconnection" in error_msg.lower():
                    module_name = module["name"]
                    update_module_error_count(module_name, error_msg)
                    
                    with self.system_state.health_lock:
                        error_counts = self.system_state.module_error_counts.get(module_name, {})
                        count = error_counts.get(error_msg, 0)
                    
                    if count >= error_threshold:
                        update_module_health_status(module, "failed")
                    break

