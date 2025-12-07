"""Enumerations for system types."""

from enum import Enum


class ProcessType(Enum):
    """Enumeration for different types of processes being managed."""
    LAUNCH_FILE = "launch_file"
    ROS_NODE = "ros_node"


class LogLevel(Enum):
    """Enumeration for different log levels with ANSI color codes."""
    INFO = ("INFO", "\033[0;32m")      # Green
    SUCCESS = ("SUCCESS", "\033[1;32m")  # Bold Green
    WARNING = ("WARNING", "\033[0;33m")  # Yellow
    ERROR = ("ERROR", "\033[0;31m")    # Red
    CRITICAL = ("CRITICAL", "\033[1;31m")  # Bold Red
    DEBUG = ("DEBUG", "\033[0;36m")     # Cyan
    
    def __init__(self, label: str, color: str):
        self.label = label
        self.color = color

