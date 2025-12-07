"""Signal handling utilities."""

import signal
import sys
from typing import Optional
from ..core.state import SystemState
from ..core.output import output_manager
from ..core.enums import LogLevel


# Global system state reference (will be set by main)
_system_state: Optional[SystemState] = None
_launch_manager = None
_shutdown_in_progress = False


def initialize_signal_handler(system_state: SystemState, launch_manager) -> None:
    """Initialize signal handler with system state and launch manager."""
    global _system_state, _launch_manager
    _system_state = system_state
    _launch_manager = launch_manager


def signal_handler(signum: int, frame) -> None:
    """
    Handle interrupt signals (Ctrl+C, SIGTERM) for graceful shutdown.
    Matches v4's behavior exactly.
    
    Args:
        signum: Signal number
        frame: Current stack frame
    """
    global _shutdown_in_progress
    
    # Prevent multiple calls
    if _shutdown_in_progress:
        import os
        os._exit(0)
        return
    
    _shutdown_in_progress = True
    
    output_manager.print_message(
        "\n\nShutdown signal received!",
        LogLevel.WARNING,
        border=True
    )
    
    if _system_state:
        _system_state.shutdown_requested = True
    
    # Cleanup all processes
    if _launch_manager:
        try:
            _launch_manager.cleanup_all_processes()
        except Exception:
            pass
    
    # Force exit immediately
    import os
    os._exit(0)


def setup_signal_handlers() -> None:
    """Configure signal handlers for graceful shutdown."""
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

