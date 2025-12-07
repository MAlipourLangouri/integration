#!/usr/bin/env python3
"""
PX4 Vision System Integration - Main Entry Point

A clean, modular Python package for managing ROS module startup, monitoring, and health checks.
"""

import os
import sys
import time
import threading
from datetime import datetime

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from integration.core.state import SystemState
from integration.core.output import output_manager
from integration.core.enums import LogLevel
from integration.config.settings import config
from integration.modules.launcher import LaunchManager
from integration.modules.monitor import initialize_monitor
from integration.monitoring.rosout_monitor import ROSOutMonitor
from integration.monitoring.camera_log_monitor import CameraLogMonitor
from integration.monitoring.health_checker import HealthChecker
from integration.utils.logging import setup_logging
from integration.utils.signals import setup_signal_handlers
from integration.utils.display import DisplayManager


def monitor_modules(system_state: SystemState) -> None:
    """
    Continuously monitor camera, MAVROS, lidar, and vision modules for health issues.
    Updates module status without shutting down the system.
    Matches v4's structure exactly.
    
    Args:
        system_state: System state instance
    """
    from integration.utils.display import display_health_status
    from integration.modules.monitor import (
        should_monitor_module,
        update_module_health_status
    )
    from integration.modules.identifier import get_monitoring_config
    from integration.core.enums import ProcessType
    
    # Filter modules to only monitor camera, lidar, vision, and MAVROS
    monitored_modules = [m for m in system_state.launched_modules if should_monitor_module(m)]
    
    output_manager.print_message(
        "Module status will be updated in real-time. Press Ctrl+C to shutdown.\n",
        LogLevel.INFO
    )
    
    # Start ROS log monitoring thread if rospy is available
    # Wait a bit before starting to avoid false positives from startup messages
    rosout_monitor_ref = {'monitor': None}  # Use dict to allow modification in nested function
    camera_monitor = None
    try:
        import rospy
        # Start monitoring in a separate thread with a delay (matches v4)
        def start_monitoring_delayed():
            time.sleep(10)  # Wait 10 seconds before starting to monitor
            rosout_monitor_ref['monitor'] = ROSOutMonitor(system_state)
            rosout_monitor_ref['monitor'].start()
        
        rosout_thread = threading.Thread(target=start_monitoring_delayed, daemon=True)
        rosout_thread.start()
        
        # Also start camera disconnect log monitoring
        camera_monitor = CameraLogMonitor(system_state)
        camera_monitor.start()
    except ImportError:
        # ROS log monitoring unavailable (rospy not found)
        pass
    except Exception:
        # Could not start ROS log monitoring
        pass
    
    # Initialize health status for monitored modules only (matches v4)
    for module in monitored_modules:
        module_name = module["name"]
        with system_state.health_lock:
            if module_name not in system_state.module_health_status:
                system_state.module_health_status[module_name] = "healthy"
            # Update launch_attempts with initial health status
            for attempt in system_state.launch_attempts:
                if attempt.get("name") == module_name:
                    attempt["health_status"] = "healthy"
                    break
    
    health_checker = HealthChecker(system_state)
    last_status_display = time.time()
    status_display_interval = 10  # Display status every 10 seconds (matches v4)
    first_check_time = time.time()
    grace_period = 30  # Wait 30 seconds before first health check to avoid false positives (matches v4)
    
    try:
        while monitored_modules and not system_state.shutdown_requested:
            # Refresh monitored modules list (in case modules are added/removed)
            monitored_modules = [m for m in system_state.launched_modules if should_monitor_module(m)]
            
            # Skip health checks during grace period (first 30 seconds)
            # This avoids false positives right after startup (matches v4)
            time_since_start = time.time() - first_check_time
            skip_health_check = time_since_start < grace_period
            
            # Check each monitored module
            for module in monitored_modules:
                try:
                    module_name = module["name"]
                    current_status = system_state.module_health_status.get(module_name, "healthy")
                    
                    # During grace period, only check process alive status, don't mark as failed (matches v4)
                    if skip_health_check:
                        # Just verify process is alive, but don't update status
                        is_alive = health_checker.check_module_health(module)
                        # If process is clearly dead during grace period, we can still mark it
                        # But be conservative - only if we're absolutely sure
                        if not is_alive and module["type"] == ProcessType.ROS_NODE.value:
                            # For ROS nodes, if process is dead, it's definitely failed
                            # But for launch files, be more conservative
                            pass  # Don't mark during grace period
                    else:
                        # After grace period, do full health check (matches v4)
                        is_alive = health_checker.check_module_health(module)
                        
                        if not is_alive:
                            # Process died - only mark as failed if it was previously healthy
                            # This avoids false positives (matches v4)
                            # For launch files, be extra conservative - they might appear dead
                            # but actually be running (roslaunch manages child processes)
                            if current_status == "healthy":
                                # For launch files, double-check by looking at error counts
                                # If there are no error pattern matches, don't mark as failed
                                # (process might just be in a state we can't detect)
                                if module["type"] == ProcessType.LAUNCH_FILE.value:
                                    # For launch files, only mark as failed if we have error pattern evidence
                                    error_counts = system_state.module_error_counts.get(module_name, {})
                                    has_error_evidence = any(count > 0 for count in error_counts.values())
                                    if has_error_evidence:
                                        update_module_health_status(module, "failed")
                                        if module.get("critical"):
                                            system_state.critical_failure_occurred = True
                                else:
                                    # For ROS nodes, if process is dead, it's definitely failed
                                    update_module_health_status(module, "failed")
                                    if module.get("critical"):
                                        system_state.critical_failure_occurred = True
                        else:
                            # Process is alive - check for error patterns in logs
                            # The ROS log monitoring thread handles error pattern detection
                            # We just need to check if module should recover (matches v4)
                            
                            # If module was previously failed but process is alive, check if we should recover
                            if current_status == "failed":
                                # Check error counts - if all are below threshold, mark as recovered
                                error_counts = system_state.module_error_counts.get(module_name, {})
                                all_below_threshold = True
                                
                                # Get monitoring config from config.yaml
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
                                    # Reset error counts and mark as healthy
                                    with system_state.health_lock:
                                        system_state.module_error_counts[module_name] = {}
                                    update_module_health_status(module, "healthy")
                            
                except Exception as e:
                    # Don't spam errors - just log debug (matches v4)
                    if config.debug_mode:
                        output_manager.print_message(
                            f"Error checking module {module.get('name', 'unknown')}: {e}",
                            LogLevel.DEBUG
                        )
            
            # Periodically display module status (only READY/FAILED) (matches v4)
            current_time = time.time()
            if current_time - last_status_display >= status_display_interval:
                # Display only module status (READY/FAILED) with separator
                display_health_status(system_state, show_separator=True)
                last_status_display = current_time
                
                # Reset error counts for modules that have been healthy for a while (matches v4)
                with system_state.health_lock:
                    for module_name, status in system_state.module_health_status.items():
                        if status == "healthy":
                            # Reset error counts for healthy modules
                            if module_name in system_state.module_error_counts:
                                system_state.module_error_counts[module_name] = {}
            
            # Sleep before next health check
            time.sleep(config.health_check_interval)
            
    except KeyboardInterrupt:
        # Suppress interruption message - only show module status (matches v4)
        pass
    
    # Final status display (matches v4)
    if not system_state.shutdown_requested:
        display_health_status(system_state)
    
    # Cleanup monitoring threads
    if rosout_monitor_ref['monitor']:
        rosout_monitor_ref['monitor'].stop()
    if camera_monitor:
        camera_monitor.stop()


def main() -> int:
    """
    Main entry point for the system startup script.
    
    Returns:
        Exit code (0 for success, 1 for failure)
    """
    
    # Initialize system state
    system_state = SystemState()
    system_state.start_time = datetime.now()
    
    # Setup logging
    system_state.logger = setup_logging()
    
    # Initialize monitor with system state
    initialize_monitor(system_state)
    
    # Setup signal handlers (will be initialized after launch_manager is created)
    from integration.utils.signals import setup_signal_handlers, initialize_signal_handler
    setup_signal_handlers()
    
    # Set environment variables
    os.environ['SYSTEM_START_DEBUG'] = 'true' if config.debug_mode else 'false'
    os.environ['ROSCONSOLE_STDOUT_LINE_BUFFERED'] = '1'
    
    # Only suppress output if debug_mode is False
    # In debug mode, show all ROS logs; in normal mode, suppress them
    if not config.debug_mode:
        output_manager.initialize()
    else:
        # In debug mode, don't suppress - show all output
        pass
    
    try:
        # Display system information
        from integration.utils.display import print_system_info, print_summary
        print_system_info(system_state)
        
        # Launch all modules
        launch_manager = LaunchManager(system_state)
        
        # Initialize signal handler with launch manager for cleanup
        from integration.utils.signals import initialize_signal_handler
        initialize_signal_handler(system_state, launch_manager)
        
        success = launch_manager.launch_all_modules()
        
        # Display summary
        print_summary(system_state)
        
        # Check for critical failures
        if not success:
            output_manager.print_message(
                "System startup aborted due to critical failures",
                LogLevel.CRITICAL,
                border=True
            )
            launch_manager.cleanup_all_processes()
            return 1
        
        # Success - enter monitoring mode
        output_manager.print_message(
            "\nAll modules launched successfully! Entering health monitoring mode...",
            LogLevel.SUCCESS,
            border=True
        )
        
        # Enter health monitoring mode
        try:
            monitor_modules(system_state)
        except KeyboardInterrupt:
            output_manager.print_message("\nShutdown requested by user", LogLevel.INFO)
        finally:
            # Cleanup on exit
            launch_manager.cleanup_all_processes()
        
        return 0
        
    except Exception as e:
        output_manager.print_message(
            f"UNHANDLED EXCEPTION: {e}",
            LogLevel.CRITICAL,
            border=True
        )
        if 'launch_manager' in locals():
            launch_manager.cleanup_all_processes()
        return 1
    finally:
        output_manager.restore()


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)

