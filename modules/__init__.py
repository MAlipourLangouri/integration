"""Module management package."""

from .identifier import get_module_identifier, get_monitoring_config
from .launcher import LaunchManager
from .monitor import (
    initialize_monitor,
    update_module_error_count,
    update_module_health_status,
    should_monitor_module,
    get_module_display_name
)

__all__ = [
    'get_module_identifier',
    'get_monitoring_config',
    'LaunchManager',
    'initialize_monitor',
    'update_module_error_count',
    'update_module_health_status',
    'should_monitor_module',
    'get_module_display_name'
]

