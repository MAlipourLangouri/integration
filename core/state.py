"""System state management."""

import threading
from datetime import datetime
from typing import List, Dict, Any, Optional
import logging


class SystemState:
    """Global state manager for the system."""
    
    def __init__(self):
        """Initialize system state."""
        self.launched_modules: List[Dict[str, Any]] = []
        self.logger: Optional[logging.Logger] = None
        self.start_time: Optional[datetime] = None
        self.shutdown_requested: bool = False
        self.critical_failure_occurred: bool = False
        
        # Track all module attempts and their results
        self.launch_attempts: List[Dict[str, Any]] = []
        
        # Track module health status (name -> status: "healthy", "degraded", "failed")
        self.module_health_status: Dict[str, str] = {}
        
        # Track error pattern counts for modules (name -> pattern -> count)
        self.module_error_counts: Dict[str, Dict[str, int]] = {}
        
        # Lock for thread-safe updates
        self.health_lock = threading.Lock()

