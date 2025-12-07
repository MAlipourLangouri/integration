"""Output management and suppression."""

import sys
import os
from typing import Optional
from .enums import LogLevel


class SuppressedOutput:
    """File-like object that suppresses all output."""
    
    def write(self, s: str) -> None:
        """Suppress write operations."""
        pass
    
    def flush(self) -> None:
        """Suppress flush operations."""
        pass


class OutputManager:
    """Manages output suppression and colored output."""
    
    def __init__(self):
        """Initialize output manager."""
        self._original_stdout = sys.stdout
        self._original_stderr = sys.stderr
        self._original_stdout_fd: Optional[int] = None
        self._original_stderr_fd: Optional[int] = None
        self._devnull_fd: Optional[int] = None
        self._suppressed_output = SuppressedOutput()
        self._initialized = False
        self._colors_enabled = True
        self._check_color_support()
    
    def _check_color_support(self) -> None:
        """Check if colors should be enabled based on config and terminal type."""
        from ..config.settings import config
        
        # Check environment variable first (highest priority)
        # GUI apps can set NO_COLOR=1 or FORCE_NO_COLOR=1 to disable colors
        if os.environ.get('NO_COLOR') or os.environ.get('FORCE_NO_COLOR'):
            self._colors_enabled = False
            return
        
        # Check config setting
        if not config.enable_colored_output:
            self._colors_enabled = False
            return
        
        # Check if stdout is a TTY (real terminal) or redirected/captured
        # If redirected (like in GUI apps), disable colors
        try:
            # Check original stdout first
            if hasattr(self._original_stdout, 'isatty'):
                is_tty = self._original_stdout.isatty()
            elif hasattr(self._original_stdout, 'fileno'):
                is_tty = os.isatty(self._original_stdout.fileno())
            else:
                # Can't determine - assume redirected (GUI app)
                is_tty = False
            
            # Also check environment variables for GUI apps
            # Many GUI apps set these to indicate they're capturing output
            gui_env_vars = ['GUI_APP', 'TERM_PROGRAM', 'VSCODE_PID', 'PYCHARM_HOSTED', 'TERMINAL_EMULATOR']
            is_gui_app = any(os.environ.get(var) for var in gui_env_vars)
            
            # Check if TERM is set to something that doesn't support colors
            term = os.environ.get('TERM', '').lower()
            no_color_terms = ['dumb', 'unknown']
            term_no_color = term in no_color_terms
            
            # Disable colors if output is redirected/captured (GUI apps)
            if is_gui_app or not is_tty or term_no_color:
                self._colors_enabled = False
            else:
                self._colors_enabled = True
        except (AttributeError, OSError, ValueError):
            # If we can't determine, assume colors disabled for safety (GUI apps)
            self._colors_enabled = False
    
    @staticmethod
    def strip_ansi_codes(text: str) -> str:
        """
        Remove ANSI color codes from a string.
        Useful for cleaning output for GUI applications.
        
        Args:
            text: Text that may contain ANSI codes
            
        Returns:
            Text with ANSI codes removed
        """
        import re
        # Remove ANSI escape sequences
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        return ansi_escape.sub('', text)
    
    @property
    def devnull_fd(self) -> Optional[int]:
        """Get the devnull file descriptor for output suppression."""
        return self._devnull_fd
        
    def initialize(self) -> None:
        """Initialize file descriptor redirection for suppressing ROS child process output."""
        if self._initialized:
            return
            
        try:
            # Save original file descriptors
            self._original_stdout_fd = os.dup(1)  # stdout
            self._original_stderr_fd = os.dup(2)  # stderr
            
            # Open /dev/null for redirection
            self._devnull_fd = os.open(os.devnull, os.O_WRONLY)
            
            # Redirect stdout/stderr to suppress all output except module status
            sys.stdout = self._suppressed_output
            sys.stderr = self._suppressed_output
            
            self._initialized = True
        except Exception:
            # If initialization fails, continue without redirection
            pass
    
    def print_message(
        self, 
        message: str, 
        level: LogLevel = LogLevel.INFO, 
        border: bool = False
    ) -> None:
        """
        Print a message with optional color and border.
        Matches v4's exact behavior - only adds ONE newline, no extra blank lines.
        
        Args:
            message: Message to print
            level: Log level (determines color)
            border: Whether to add a border around the message
        """
        if border:
            self._print_with_border(message, level)
        else:
            self._print_direct(message, level)
    
    def _print_direct(self, message: str, level: LogLevel) -> None:
        """
        Print message directly to file descriptor, matching v4's exact behavior.
        Only adds ONE newline at the end, no extra blank lines.
        """
        import re
        
        message_stripped = message.strip()
        
        # Pattern matching exactly like v4
        # Pattern 1: Module status (READY/FAILED)
        module_status_pattern = r"^(.+?)\s*:\s*(READY|FAILED)$"
        match = re.match(module_status_pattern, message_stripped)
        
        if match:
            # This is a module status message - show it in terminal (no color, plain text like v4)
            module_name = match.group(1).strip()
            status = match.group(2).strip()
            status_message = f"{module_name} {status}"
            
            if status == "READY":
                if self._original_stdout_fd:
                    os.write(self._original_stdout_fd, (status_message + "\n").encode())
                else:
                    self._original_stdout.write(status_message + "\n")
                    self._original_stdout.flush()
            elif status == "FAILED":
                if self._original_stderr_fd:
                    os.write(self._original_stderr_fd, (status_message + "\n").encode())
                else:
                    self._original_stderr.write(status_message + "\n")
                    self._original_stderr.flush()
        elif "starting to launch !" in message_stripped:
            # Pattern 2: Launch start message (plain text, one newline)
            if self._original_stdout_fd:
                os.write(self._original_stdout_fd, (message_stripped + "\n").encode())
            else:
                self._original_stdout.write(message_stripped + "\n")
                self._original_stdout.flush()
        elif message_stripped.startswith("Retry ") and message_stripped.endswith("!"):
            # Pattern 3: Retry message (plain text, one newline)
            if self._original_stdout_fd:
                os.write(self._original_stdout_fd, (message_stripped + "\n").encode())
            else:
                self._original_stdout.write(message_stripped + "\n")
                self._original_stdout.flush()
        elif message_stripped == "Retrying FAILED STOP SYSTEM.":
            # Pattern 4: Stop system message
            if self._original_stderr_fd:
                os.write(self._original_stderr_fd, (message_stripped + "\n").encode())
            else:
                self._original_stderr.write(message_stripped + "\n")
                self._original_stderr.flush()
        elif message_stripped == "-----------":
            # Pattern 5: Separator
            if self._original_stdout_fd:
                os.write(self._original_stdout_fd, (message_stripped + "\n").encode())
            else:
                self._original_stdout.write(message_stripped + "\n")
                self._original_stdout.flush()
        else:
            # Other messages - use colored output only if enabled
            if self._colors_enabled:
                color = level.color if hasattr(level, 'color') else ""
                reset = "\033[0m"
                colored_message = f"{color}{message_stripped}{reset}\n"
            else:
                # No colors - plain text for GUI apps
                colored_message = f"{message_stripped}\n"
            
            if self._original_stdout_fd:
                os.write(self._original_stdout_fd, colored_message.encode())
            else:
                self._original_stdout.write(colored_message)
                self._original_stdout.flush()
    
    def _print_with_border(self, message: str, level: LogLevel) -> None:
        """Print message with border."""
        from ..config.settings import config
        
        width = config.message_border_width
        char = config.message_border_char
        
        border = char * width
        
        if self._colors_enabled:
            color = level.color if hasattr(level, 'color') else ""
            reset = "\033[0m"
            border_msg = f"{color}{border}{reset}\n"
            msg_line = f"{color}{message}{reset}\n"
        else:
            # No colors - plain text for GUI apps
            border_msg = f"{border}\n"
            msg_line = f"{message}\n"
        
        if self._original_stdout_fd:
            os.write(self._original_stdout_fd, border_msg.encode())
            os.write(self._original_stdout_fd, msg_line.encode())
            os.write(self._original_stdout_fd, border_msg.encode())
        else:
            self._original_stdout.write(border_msg)
            self._original_stdout.write(msg_line)
            self._original_stdout.write(border_msg)
            self._original_stdout.flush()
    
    def print_header(self, title: str) -> None:
        """Print a header with border."""
        self.print_message(title, LogLevel.INFO, border=True)
    
    def _print_colored(self, message: str, level: LogLevel) -> None:
        """
        Legacy method for backward compatibility.
        Now just calls print_message.
        """
        self.print_message(message, level)
    
    def disable_colors(self) -> None:
        """
        Force disable colors (useful for GUI applications).
        This overrides config and auto-detection.
        """
        self._colors_enabled = False
    
    def enable_colors(self) -> None:
        """
        Force enable colors (if supported).
        Re-checks color support.
        """
        self._check_color_support()
    
    def restore(self) -> None:
        """Restore original stdout/stderr."""
        if self._initialized:
            sys.stdout = self._original_stdout
            sys.stderr = self._original_stderr
            if self._devnull_fd:
                os.close(self._devnull_fd)
            self._initialized = False


# Global output manager instance
output_manager = OutputManager()

