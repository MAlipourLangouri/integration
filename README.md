# PX4 Vision System Integration

A clean, modular Python package for managing ROS module startup, monitoring, and health checks.

## Structure

```
integration/
├── __init__.py          # Package initialization
├── main.py              # Main entry point
├── config/              # Configuration management
│   ├── __init__.py
│   ├── loader.py        # YAML config loader
│   └── settings.py      # Configuration settings class
├── core/                # Core functionality
│   ├── __init__.py
│   ├── enums.py         # Enumerations (ProcessType, LogLevel)
│   ├── state.py         # SystemState class
│   └── output.py        # Output management
├── modules/             # Module management
│   ├── __init__.py
│   ├── identifier.py    # Module identification
│   ├── launcher.py      # Launch manager
│   └── monitor.py       # Health monitoring utilities
├── monitoring/          # Monitoring functionality
│   ├── __init__.py
│   ├── rosout_monitor.py      # ROS log monitoring
│   ├── camera_log_monitor.py  # Camera log monitoring
│   └── health_checker.py       # Health checking logic
└── utils/              # Utilities
    ├── __init__.py
    ├── logging.py      # Logging setup
    ├── signals.py      # Signal handlers
    └── display.py      # Display utilities
```

## Features

- **Modular Design**: Clean separation of concerns with dedicated modules
- **Type Hints**: Full type annotations for better IDE support
- **Configuration-Driven**: All settings loaded from `config.yaml`
- **Thread-Safe**: Proper locking for concurrent operations
- **Pythonic**: Follows PEP 8 and Python best practices

## Usage

```bash
# Run the integration system
python3 integration/main.py

# Or make it executable and run directly
./integration/main.py
```

## Key Components

### Config Module
- Loads configuration from `config.yaml`
- Provides `Config` dataclass with all settings
- Handles module enabled flags

### Core Module
- `ProcessType`: Enum for launch file vs ROS node
- `LogLevel`: Enum for log levels with colors
- `SystemState`: Global state manager
- `OutputManager`: Handles output suppression and colored output

### Modules Package
- `LaunchManager`: Launches ROS launch files and nodes
- `ModuleMonitor`: Health monitoring utilities
- Module identification and display name generation

### Monitoring Package
- `ROSOutMonitor`: Monitors `/rosout` topic for errors
- `CameraLogMonitor`: Monitors camera disconnect log file
- `HealthChecker`: Checks module health and recovery

### Utils Package
- Logging setup
- Signal handlers for graceful shutdown
- Display formatting utilities

## Design Principles

1. **Separation of Concerns**: Each module has a single responsibility
2. **Dependency Injection**: SystemState passed to components that need it
3. **Configuration Over Code**: All patterns and settings in config.yaml
4. **Error Handling**: Graceful degradation and proper error reporting
5. **Thread Safety**: Proper locking for shared state

## Extending

To add new functionality:

1. Create a new module in the appropriate package
2. Follow existing patterns and conventions
3. Add type hints and docstrings
4. Update `__init__.py` exports
5. Integrate into `main.py` if needed

## Notes

- This is a refactored, pythonic version of `system_start_v4.py`
- All hardcoded patterns moved to `config.yaml`
- Maintains backward compatibility with existing config structure
- Designed for maintainability and extensibility

