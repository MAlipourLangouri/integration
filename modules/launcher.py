"""Module launcher for ROS launch files and nodes."""

import os
import subprocess
import time
import roslaunch
from datetime import datetime
from typing import Optional, Dict, Any, List
from ..config.settings import config
from ..core.enums import ProcessType, LogLevel
from ..core.output import output_manager
from ..core.state import SystemState
from .monitor import get_module_display_name
from .verifier import verify_module_success


class LaunchManager:
    """Manages launching of ROS modules."""
    
    def __init__(self, system_state: SystemState):
        """
        Initialize launch manager.
        
        Args:
            system_state: System state instance
        """
        self.system_state = system_state
    
    def launch_all_modules(self) -> bool:
        """
        Launch all configured modules.
        Matches v4's structure exactly.
        
        Returns:
            True if all critical modules launched successfully
        """
        all_modules_ok = True
        
        # Filter enabled launch files and track skipped ones
        enabled_launch_files = [item for item in config.launch_files if item["enabled"]()]
        skipped_launch_files = [item for item in config.launch_files if not item["enabled"]()]
        
        # Record skipped modules
        for item in skipped_launch_files:
            self.system_state.launch_attempts.append({
                "name": item["launch_file"],
                "type": "Launch File",
                "status": "skipped",
                "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                "critical": item["critical"],
                "description": item["description"]
            })
        
        # Launch launch files
        for item in enabled_launch_files:
            module_display_name = get_module_display_name(item["description"], item["launch_file"])
            output_manager.print_message(f"{module_display_name} starting to launch !", LogLevel.INFO)
            
            success = self._launch_launch_file(item, module_display_name)
            if not success:
                all_modules_ok = False
                if item.get("critical", False):
                    if config.enable_error_checking and config.stop_on_critical_failure:
                        return False
                if config.enable_error_checking and config.stop_on_any_failure:
                    return False
        
        # Filter enabled ROS nodes and track skipped ones
        enabled_ros_nodes = [item for item in config.ros_nodes if item["enabled"]()]
        skipped_ros_nodes = [item for item in config.ros_nodes if not item["enabled"]()]
        
        # Record skipped nodes
        for item in skipped_ros_nodes:
            node_name = f"{item['package']}/{item['node_script']}"
            self.system_state.launch_attempts.append({
                "name": node_name,
                "type": "ROS Node",
                "status": "skipped",
                "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                "critical": item["critical"],
                "description": item["description"]
            })
        
        # Launch ROS nodes
        for item in enabled_ros_nodes:
            module_display_name = get_module_display_name(item["description"])
            output_manager.print_message(f"{module_display_name} starting to launch !", LogLevel.INFO)
            
            success = self._launch_ros_node(item, module_display_name)
            if not success:
                all_modules_ok = False
                if item.get("critical", False):
                    if config.enable_error_checking and config.stop_on_critical_failure:
                        return False
                if config.enable_error_checking and config.stop_on_any_failure:
                    return False
        
        return all_modules_ok
    
    def _launch_launch_file(self, item: Dict[str, Any], module_display_name: str) -> bool:
        """Launch a ROS launch file with verification. Matches v4's structure exactly."""
        package = item["package"]
        launch_file = item["launch_file"]
        description = item["description"]
        verify_messages = item.get("verify_messages", [])
        verify_timeout = item.get("verify_timeout", 30)
        error_messages = item.get("error_messages")
        
        # Initialize variables for retry loop (matches v4 exactly)
        process = None
        verified = False
        launch_success = False
        
        try:
            # Retry loop for both launch and verification (matches v4 exactly)
            for attempt in range(config.module_retry_attempts):
                try:
                    # Clean up previous failed attempt (matches v4)
                    if process is not None:
                        try:
                            process.shutdown()
                        except:
                            pass
                        process = None
                    
                    # Show retry message if not first attempt (matches v4 exactly)
                    if attempt > 0:
                        output_manager.print_message(f"Retry {module_display_name}!", LogLevel.INFO)
                    
                    # Launch the module
                    uuid = roslaunch.rlutil.get_or_generate_uuid(None, False)
                    # Suppress roslaunch logging if debug mode is disabled
                    if not config.debug_mode:
                        import logging as std_logging
                        roslaunch_logger = std_logging.getLogger('roslaunch')
                        roslaunch_logger.setLevel(std_logging.CRITICAL)
                        roslaunch_parent_logger = std_logging.getLogger('roslaunch.parent')
                        roslaunch_parent_logger.setLevel(std_logging.CRITICAL)
                    roslaunch.configure_logging(uuid)
                    
                    launch_file_path = roslaunch.rlutil.resolve_launch_arguments(
                        [package, launch_file]
                    )[0]
                    
                    launch = roslaunch.parent.ROSLaunchParent(uuid, [launch_file_path])
                    
                    # Suppress roslaunch output if debug mode is disabled
                    if not config.debug_mode:
                        import contextlib
                        # Use the output manager's devnull file descriptor
                        devnull_fd = output_manager.devnull_fd
                        
                        if devnull_fd is not None:
                            # Save current file descriptors
                            saved_stdout = os.dup(1)
                            saved_stderr = os.dup(2)
                            
                            # Redirect stdout and stderr to /dev/null
                            os.dup2(devnull_fd, 1)
                            os.dup2(devnull_fd, 2)
                            
                            try:
                                launch.start()
                            finally:
                                # Restore original file descriptors
                                os.dup2(saved_stdout, 1)
                                os.dup2(saved_stderr, 2)
                                os.close(saved_stdout)
                                os.close(saved_stderr)
                        else:
                            # Fallback: use contextlib redirect
                            with open(os.devnull, 'w') as devnull:
                                with contextlib.redirect_stdout(devnull), contextlib.redirect_stderr(devnull):
                                    launch.start()
                    else:
                        launch.start()
                    
                    process = launch
                    
                    if process is not None:
                        # Process launched - now verify it's actually working (matches v4)
                        # Note: v4 prints empty line here, but we skip it to avoid extra blank lines
                        verified = True
                        if verify_messages:
                            verified = verify_module_success(
                                module_name=launch_file,
                                verify_messages=verify_messages,
                                timeout=verify_timeout,
                                error_messages=error_messages
                            )
                        
                        if verified:
                            # Successfully launched AND verified
                            launch_success = True
                            break
                        else:
                            # Verification failed - will retry (matches v4)
                            if attempt < config.module_retry_attempts - 1:
                                # Clean up failed process before retry
                                try:
                                    process.shutdown()
                                except:
                                    pass
                                process = None
                                time.sleep(config.retry_delay_seconds)
                    else:
                        # Launch failed - will retry (matches v4)
                        if attempt < config.module_retry_attempts - 1:
                            time.sleep(config.retry_delay_seconds)
                            
                except Exception as e:
                    # Launch failed - will retry (matches v4)
                    if attempt < config.module_retry_attempts - 1:
                        time.sleep(config.retry_delay_seconds)
            
            # Check final result after all retry attempts (matches v4)
            if launch_success and verified:
                # Successfully launched AND verified - add to tracking list
                self.system_state.launched_modules.append({
                    "name": launch_file,
                    "process": process,
                    "type": ProcessType.LAUNCH_FILE.value,
                    "critical": item.get("critical", False),
                    "failed_reported": False,
                    "description": description,
                    "verify_messages": verify_messages,
                    "error_messages": error_messages
                })
                
                # Record successful attempt (matches v4)
                self.system_state.launch_attempts.append({
                    "name": launch_file,
                    "type": "Launch File",
                    "status": "success",
                    "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    "critical": item.get("critical", False),
                    "description": description,
                    "attempts": config.module_retry_attempts if not launch_success else 1,
                    "verified": True
                })
                
                # Show status message (matches v4)
                output_manager.print_message(f"{module_display_name} : READY", LogLevel.SUCCESS)
                
                time.sleep(item.get("delay", 5))
                return True
            else:
                # All retry attempts failed (matches v4)
                # Record as failed
                self.system_state.launch_attempts.append({
                    "name": launch_file,
                    "type": "Launch File",
                    "status": "failed",
                    "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    "critical": item.get("critical", False),
                    "description": description,
                    "attempts": config.module_retry_attempts,
                    "error": "Failed to launch and verify after all retry attempts",
                    "verified": False
                })
                
                # Show status message (matches v4)
                output_manager.print_message(f"{module_display_name} : FAILED", LogLevel.ERROR)
                
                return False
                
        except Exception as e:
            # Exception during retry loop (matches v4)
            self.system_state.launch_attempts.append({
                "name": launch_file,
                "type": "Launch File",
                "status": "failed",
                "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                "critical": item.get("critical", False),
                "description": description,
                "attempts": config.module_retry_attempts,
                "error": f"Exception during launch: {e}",
                "verified": False
            })
            
            output_manager.print_message(f"{module_display_name} : FAILED", LogLevel.ERROR)
            return False
    
    def _launch_ros_node(self, item: Dict[str, Any], module_display_name: str) -> bool:
        """Launch a ROS node with verification. Matches v4's structure."""
        package = item["package"]
        node_script = item["node_script"]
        description = item["description"]
        node_name = f"{package}/{node_script}"
        verify_messages = item.get("verify_messages", [])
        verify_timeout = item.get("verify_timeout", 30)
        error_messages = item.get("error_messages")
        
        # Retry loop (matches v4)
        for attempt in range(config.module_retry_attempts):
            try:
                cmd = f"source {config.ros_setup_script} && rosrun {package} {node_script}"
                
                # Suppress output if debug mode is disabled
                if config.debug_mode:
                    process = subprocess.Popen(
                        cmd,
                        shell=True,
                        executable="/bin/bash"
                    )
                else:
                    process = subprocess.Popen(
                        cmd,
                        shell=True,
                        executable="/bin/bash",
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL
                    )
                
                # Wait a bit for process to start
                time.sleep(config.node_startup_verification_time)
                
                # Check if process is still running
                if process.poll() is not None:
                    # Process already exited - failed
                    if attempt < config.module_retry_attempts - 1:
                        time.sleep(config.retry_delay_seconds)
                        continue
                    else:
                        break
                
                # If verify_messages specified, verify them
                verified = True
                if verify_messages:
                    verified = verify_module_success(
                        module_name=node_name,
                        verify_messages=verify_messages,
                        timeout=verify_timeout,
                        error_messages=error_messages
                    )
                
                if verified:
                    # Successfully launched AND verified
                    # Add to launched modules
                    self.system_state.launched_modules.append({
                        "name": node_name,
                        "process": process,
                        "type": ProcessType.ROS_NODE.value,
                        "critical": item.get("critical", False),
                        "failed_reported": False,
                        "description": description,
                        "node_script": node_script,
                        "package": package
                    })
                    
                    # Record successful attempt (matches v4)
                    self.system_state.launch_attempts.append({
                        "name": node_name,
                        "type": "ROS Node",
                        "status": "success",
                        "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        "critical": item.get("critical", False),
                        "description": description,
                        "attempts": attempt + 1
                    })
                    
                    # Show status message (matches v4)
                    output_manager.print_message(f"{module_display_name} : READY", LogLevel.SUCCESS)
                    
                    time.sleep(item.get("delay", 5))
                    return True
                else:
                    # Verification failed - will retry
                    if attempt < config.module_retry_attempts - 1:
                        try:
                            process.terminate()
                            process.wait(timeout=3)
                        except:
                            try:
                                process.kill()
                            except:
                                pass
                        time.sleep(config.retry_delay_seconds)
                    else:
                        try:
                            process.terminate()
                            process.wait(timeout=3)
                        except:
                            try:
                                process.kill()
                            except:
                                pass
                        break
                        
            except Exception as e:
                # Launch failed - will retry
                if attempt < config.module_retry_attempts - 1:
                    time.sleep(config.retry_delay_seconds)
                else:
                    break
        
        # All retry attempts failed
        # Record failed attempt (matches v4)
        self.system_state.launch_attempts.append({
            "name": node_name,
            "type": "ROS Node",
            "status": "failed",
            "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            "critical": item.get("critical", False),
            "description": description,
            "attempts": config.module_retry_attempts,
            "error": f"Failed to launch and verify after all retry attempts"
        })
        
        # Show status message (matches v4)
        output_manager.print_message(f"{module_display_name} : FAILED", LogLevel.ERROR)
        
        return False
    
    def cleanup_all_processes(self) -> None:
        """Cleanup all launched processes."""
        for module in self.system_state.launched_modules:
            self._terminate_process(module)
    
    def _terminate_process(self, module: Dict[str, Any]) -> bool:
        """Terminate a process."""
        module_name = module["name"]
        process = module["process"]
        process_type = module["type"]
        
        try:
            output_manager.print_message(f"Terminating: {module_name}", LogLevel.INFO)
            
            if process_type == ProcessType.LAUNCH_FILE.value:
                process.shutdown()
                return True
            elif process_type == ProcessType.ROS_NODE.value:
                process.terminate()
                try:
                    process.wait(timeout=config.shutdown_timeout)
                    return True
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=config.force_kill_timeout)
                    return True
        except Exception:
            return False
        
        return False

