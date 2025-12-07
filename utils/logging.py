"""Logging setup utilities."""

import logging
import os
from datetime import datetime
from typing import Optional
from ..config.settings import config
from ..core.state import SystemState


def setup_logging() -> logging.Logger:
    """
    Setup logging to file and console.
    
    Returns:
        Configured logger instance
    """
    # Create log directory if it doesn't exist
    os.makedirs(config.log_directory, exist_ok=True)
    
    # Create log filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_filename = f"{config.log_file_prefix}_{timestamp}.log"
    log_path = os.path.join(config.log_directory, log_filename)
    
    # Configure logging
    logger = logging.getLogger('system_start')
    logger.setLevel(logging.DEBUG if config.debug_mode else logging.INFO)
    
    # Remove existing handlers
    logger.handlers.clear()
    
    # File handler
    file_handler = logging.FileHandler(log_path)
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)
    
    # Console handler (only if verbose logging enabled)
    if config.verbose_logging:
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_formatter = logging.Formatter('%(levelname)s - %(message)s')
        console_handler.setFormatter(console_formatter)
        logger.addHandler(console_handler)
    
    logger.info(f"Logging initialized. Log file: {log_path}")
    
    return logger

