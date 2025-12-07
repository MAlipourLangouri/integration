"""Module verification utilities."""

import os
import time
from typing import List, Optional


def verify_module_success(module_name: str, verify_messages: List[str], 
                         timeout: int, error_messages: Optional[List[str]] = None) -> bool:
    """
    Monitor ROS logs to verify a module launched successfully.
    Looks for specific success messages and checks for error messages.
    Matches v4's exact logic.
    
    Args:
        module_name: Name of the module for logging
        verify_messages: List of success messages to look for
        timeout: Seconds to wait for messages
        error_messages: List of error messages that indicate failure
        
    Returns:
        True if all verification messages found and no errors, False otherwise
    """
    if not verify_messages:
        return True
    
    # Get the latest ROS log directory
    # ROS creates a 'latest' symlink, but if it doesn't exist, find the most recent directory
    ros_log_base = os.path.expanduser("~/.ros/log")
    ros_log_dir = os.path.join(ros_log_base, "latest")
    
    # If 'latest' symlink doesn't exist, find the most recent log directory
    if not os.path.exists(ros_log_dir):
        if not os.path.exists(ros_log_base):
            return True  # Don't fail if logs aren't available
        
        # Find the most recently modified directory
        try:
            log_dirs = [
                os.path.join(ros_log_base, d)
                for d in os.listdir(ros_log_base)
                if os.path.isdir(os.path.join(ros_log_base, d))
            ]
            if log_dirs:
                ros_log_dir = max(log_dirs, key=os.path.getmtime)
            else:
                return True  # No log directories found
        except Exception:
            return True  # Don't fail if we can't find logs
    
    messages_found = set()
    start_time = time.time()
    
    while time.time() - start_time < timeout:
        try:
            # Read all log files in the latest directory
            for log_file in os.listdir(ros_log_dir):
                if log_file.endswith('.log'):
                    log_path = os.path.join(ros_log_dir, log_file)
                    try:
                        with open(log_path, 'r') as f:
                            # Read last 1000 lines to avoid reading huge files
                            lines = f.readlines()[-1000:]
                            content = ''.join(lines)
                            
                            # Check for ERROR messages first - fail immediately
                            if error_messages:
                                for error_msg in error_messages:
                                    if error_msg in content:
                                        return False
                            
                            # Check for each verification message
                            for msg in verify_messages:
                                if msg in content and msg not in messages_found:
                                    messages_found.add(msg)
                    except:
                        continue
            
            # Check if all messages found
            if len(messages_found) == len(verify_messages):
                return True
            
            # Wait a bit before checking again
            time.sleep(0.5)
            
        except Exception as e:
            time.sleep(0.5)
    
    # Timeout reached
    return False

