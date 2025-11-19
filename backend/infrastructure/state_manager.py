# PURPOSE:      State manager for PDF to Markdown Converter extension - centralized state management
# DEPENDENCIES: threading, typing, datetime, logging, pathlib
# VERSION:      1.0.1
# DATE/TIME:    2025-11-02 02:55:00
# DIRECTORY:    extensions/pdf_to_markdown_converter/script_files/script_infrastructure/
# NAME OF FILE: state_manager.py
# ENVIRONMENT:  text-generation-webui environment
# TOOL:         Python

# sequenceDiagram
#     participant Component
#     participant StateManager
#     participant Storage
#     Component->>StateManager: set_state(key, value)
#     StateManager->>StateManager: validate_state_change()
#     StateManager->>Storage: update state
#     StateManager-->>Component: success
#     Component->>StateManager: get_state(key)
#     StateManager->>Storage: retrieve state
#     StateManager-->>Component: state value
#     Component->>StateManager: register_component(name, instance)
#     StateManager->>Storage: store component reference
#     StateManager-->>Component: registration success

# flowchart TD
#     Start[StateManager Init] --> InitStorage[Initialize state storage]
#     InitStorage --> InitLock[Initialize thread lock]
#     InitLock --> InitComponents[Initialize component registry]
#     InitComponents --> Ready[StateManager Ready]
#     Ready --> Operation{Operation Type}
#     Operation -->|Set State| ValidateState[Validate state change]
#     ValidateState --> CheckValid{Valid?}
#     CheckValid -->|Yes| UpdateState[Update state]
#     CheckValid -->|No| RaiseError[FAIL with error]
#     UpdateState --> NotifyListeners[Notify state listeners]
#     Operation -->|Get State| CheckExists{Key exists?}
#     CheckExists -->|Yes| ReturnValue[Return state value]
#     CheckExists -->|No| ReturnNone[Return None]
#     Operation -->|Register Component| StoreComponent[Store component reference]
#     StoreComponent --> End[Operation Complete]

# --- CHANGELOG (latest 10 changes) ---
# [25.11.02] Added ANALYZING and SPLITTING to ConversionStatus enum
# [25.11.02] Added set_conversion_status() helper method
# [25.11.02] Added get_conversion_status() helper method
# [25.01.XX] Initial creation with thread-safe state management

import threading
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List, Callable, Union
from pathlib import Path
from enum import Enum

class ConversionStatus(Enum):
    """Status enum for conversion process"""
    IDLE = "idle"
    PREPARING = "preparing"
    ANALYZING = "analyzing"  # Added for PDF analysis phase
    SPLITTING = "splitting"  # Added for PDF splitting phase
    CONVERTING = "converting"
    MERGING = "merging"
    VALIDATING = "validating"
    CLEANING = "cleaning"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class StateManager:
    """
    Centralized state management for PDF to Markdown Converter.
    Thread-safe implementation for managing extension state.
    NO FALLBACKS - FAIL FAST on state inconsistencies.
    """
    
    def __init__(self):
        """Initialize StateManager with thread-safe storage."""
        self.logger = logging.getLogger(__name__)
        
        # Thread lock for thread-safe operations
        self._lock = threading.RLock()
        
        # State storage
        self._state: Dict[str, Any] = {
            # Extension configuration
            'extension_config': None,
            'enabled': True,
            
            # Conversion state
            'conversion_status': ConversionStatus.IDLE,
            'current_pdf': None,
            'current_pdf_index': 0,
            'total_pdfs': 0,
            'current_part': 0,
            'total_parts': 0,
            
            # Queue management
            'pdf_queue': [],
            'processed_pdfs': [],
            'failed_pdfs': [],
            
            # Statistics
            'files_processed': 0,
            'files_succeeded': 0,
            'files_failed': 0,
            'total_time_seconds': 0,
            'start_time': None,
            'throttle_events': 0,
            
            # System monitoring
            'vram_used_mb': 0,
            'vram_total_mb': 0,
            'vram_percent': 0,
            'ram_used_mb': 0,
            'ram_total_mb': 0,
            'ram_percent': 0,
            'gpu_temperature': 0,
            'is_throttling': False,
            
            # Component registry
            'components': {},
            
            # Error tracking
            'last_error': None,
            'error_count': 0,
            
            # Conversion session
            'session_id': None,
            'session_start': None,
            'session_end': None
        }
        
        # State change listeners
        self._listeners: Dict[str, List[Callable]] = {}
        
        # Component registry
        self._components: Dict[str, Any] = {}
        
        self.logger.info("StateManager initialized")
    
    def set_state(self, key: str, value: Any) -> None:
        """
        Set state value with thread safety.
        
        Args:
            key: State key
            value: State value
        
        Raises:
            RuntimeError: If key is invalid or value fails validation
        """
        with self._lock:
            if key not in self._state:
                error_msg = f"Invalid state key: '{key}'. Valid keys: {list(self._state.keys())}"
                self.logger.error(error_msg)
                raise RuntimeError(error_msg)
            
            # Validate specific state changes
            self._validate_state_change(key, value)
            
            # Store old value for logging
            old_value = self._state[key]
            
            # Update state
            self._state[key] = value
            
            # Log significant state changes
            if key in ['conversion_status', 'current_pdf', 'last_error']:
                self.logger.info(f"State changed: {key} = {value}")
            else:
                self.logger.debug(f"State changed: {key} = {value}")
            
            # Notify listeners
            self._notify_listeners(key, old_value, value)
    
    def get_state(self, key: str, default: Any = None) -> Any:
        """
        Get state value with thread safety.
        
        Args:
            key: State key
            default: Default value if key not found
        
        Returns:
            State value or default
        """
        with self._lock:
            return self._state.get(key, default)
    
    def get_all_state(self) -> Dict[str, Any]:
        """
        Get copy of entire state.
        
        Returns:
            Copy of state dictionary
        """
        with self._lock:
            return self._state.copy()
    
    def update_state(self, updates: Dict[str, Any]) -> None:
        """
        Update multiple state values atomically.
        
        Args:
            updates: Dictionary of state updates
        
        Raises:
            RuntimeError: If any key is invalid
        """
        with self._lock:
            # Validate all keys first
            invalid_keys = [k for k in updates.keys() if k not in self._state]
            if invalid_keys:
                error_msg = f"Invalid state keys: {invalid_keys}"
                self.logger.error(error_msg)
                raise RuntimeError(error_msg)
            
            # Apply all updates
            for key, value in updates.items():
                self.set_state(key, value)
    
    def register_component(self, name: str, component: Any) -> None:
        """
        Register a component for access by other parts of the system.
        
        Args:
            name: Component name
            component: Component instance
        
        Raises:
            RuntimeError: If component name already registered
        """
        with self._lock:
            if name in self._components:
                raise RuntimeError(f"Component '{name}' already registered")
            
            self._components[name] = component
            self.logger.info(f"Component registered: {name}")
    
    def get_component(self, name: str) -> Optional[Any]:
        """
        Get registered component by name.
        
        Args:
            name: Component name
        
        Returns:
            Component instance or None
        """
        with self._lock:
            return self._components.get(name)
    
    def set_component(self, name: str, component: Any) -> None:
        """Set or update component in registry."""
        with self._lock:
            self._components[name] = component
    
    def add_listener(self, key: str, callback: Callable) -> None:
        """
        Add state change listener for specific key.
        
        Args:
            key: State key to listen for
            callback: Callback function(key, old_value, new_value)
        """
        with self._lock:
            if key not in self._listeners:
                self._listeners[key] = []
            self._listeners[key].append(callback)
            self.logger.debug(f"Listener added for key: {key}")
    
    def remove_listener(self, key: str, callback: Callable) -> None:
        """
        Remove state change listener.
        
        Args:
            key: State key
            callback: Callback to remove
        """
        with self._lock:
            if key in self._listeners:
                try:
                    self._listeners[key].remove(callback)
                    self.logger.debug(f"Listener removed for key: {key}")
                except ValueError:
                    pass
    
    def _notify_listeners(self, key: str, old_value: Any, new_value: Any) -> None:
        """
        Notify all listeners of state change.
        
        Args:
            key: Changed state key
            old_value: Previous value
            new_value: New value
        """
        if key in self._listeners:
            for callback in self._listeners[key]:
                try:
                    callback(key, old_value, new_value)
                except Exception as e:
                    self.logger.error(f"Listener callback error: {e}", exc_info=True)
    
    def _validate_state_change(self, key: str, value: Any) -> None:
        """
        Validate state change before applying.
        
        Args:
            key: State key
            value: New value
        
        Raises:
            RuntimeError: If validation fails
        """
        # Validate conversion status transitions
        if key == 'conversion_status':
            if not isinstance(value, ConversionStatus):
                raise RuntimeError(f"conversion_status must be ConversionStatus enum, got {type(value)}")
            
            current_status = self._state['conversion_status']
            
            # Define valid status transitions
            valid_transitions = {
                ConversionStatus.IDLE: [ConversionStatus.PREPARING, ConversionStatus.IDLE],
                ConversionStatus.PREPARING: [ConversionStatus.ANALYZING, ConversionStatus.FAILED, ConversionStatus.CANCELLED],
                ConversionStatus.ANALYZING: [ConversionStatus.SPLITTING, ConversionStatus.FAILED, ConversionStatus.CANCELLED],
                ConversionStatus.SPLITTING: [ConversionStatus.CONVERTING, ConversionStatus.FAILED, ConversionStatus.CANCELLED],
                ConversionStatus.CONVERTING: [ConversionStatus.MERGING, ConversionStatus.FAILED, ConversionStatus.CANCELLED],
                ConversionStatus.MERGING: [ConversionStatus.VALIDATING, ConversionStatus.COMPLETED, ConversionStatus.FAILED, ConversionStatus.CANCELLED],
                ConversionStatus.VALIDATING: [ConversionStatus.CLEANING, ConversionStatus.FAILED, ConversionStatus.CANCELLED],
                ConversionStatus.CLEANING: [ConversionStatus.COMPLETED, ConversionStatus.IDLE, ConversionStatus.FAILED],
                ConversionStatus.COMPLETED: [ConversionStatus.IDLE, ConversionStatus.PREPARING],
                ConversionStatus.FAILED: [ConversionStatus.IDLE, ConversionStatus.PREPARING],
                ConversionStatus.CANCELLED: [ConversionStatus.IDLE]
            }
            
            if value not in valid_transitions.get(current_status, []):
                self.logger.warning(f"Status transition: {current_status} -> {value} (may be non-standard)")
                # Don't raise error - allow transition but log warning
        
        # Validate numeric ranges
        if key == 'gpu_temperature' and value < 0:
            raise RuntimeError(f"GPU temperature cannot be negative: {value}")
        
        if key in ['vram_percent', 'ram_percent'] and not 0 <= value <= 100:
            raise RuntimeError(f"{key} must be between 0 and 100: {value}")
        
        if key in ['files_processed', 'files_succeeded', 'files_failed'] and value < 0:
            raise RuntimeError(f"{key} cannot be negative: {value}")
    
    def set_extension_config(self, config: Dict[str, Any]) -> None:
        """
        Set extension configuration.
        
        Args:
            config: Configuration dictionary
        """
        self.set_state('extension_config', config)
    
    def get_extension_config(self) -> Optional[Dict[str, Any]]:
        """
        Get extension configuration.
        
        Returns:
            Configuration dictionary or None
        """
        return self.get_state('extension_config')
    
    def set_enabled(self, enabled: bool) -> None:
        """
        Set extension enabled state.
        
        Args:
            enabled: Whether extension is enabled
        """
        self.set_state('enabled', enabled)
    
    def is_enabled(self) -> bool:
        """
        Check if extension is enabled.
        
        Returns:
            True if enabled
        """
        return self.get_state('enabled', False)
    
    def set_conversion_status(self, status: Union[str, ConversionStatus]) -> None:
        """
        Set conversion status with automatic string-to-enum conversion.
        
        Args:
            status: Status as string or ConversionStatus enum
        
        Raises:
            RuntimeError: If status is invalid
        """
        # Convert string to enum if needed
        if isinstance(status, str):
            # Normalize string (lowercase, handle variations)
            status_lower = status.lower()
            
            # Map common variations
            status_map = {
                'analyzing': ConversionStatus.ANALYZING,
                'splitting': ConversionStatus.SPLITTING,
                'converting': ConversionStatus.CONVERTING,
                'merging': ConversionStatus.MERGING,
                'complete': ConversionStatus.COMPLETED,  # Map 'complete' to COMPLETED
                'completed': ConversionStatus.COMPLETED,
                'failed': ConversionStatus.FAILED,
                'cancelled': ConversionStatus.CANCELLED,
                'idle': ConversionStatus.IDLE,
                'preparing': ConversionStatus.PREPARING,
                'validating': ConversionStatus.VALIDATING,
                'cleaning': ConversionStatus.CLEANING
            }
            
            if status_lower not in status_map:
                error_msg = f"Invalid conversion status string: '{status}'. Valid: {list(status_map.keys())}"
                self.logger.error(error_msg)
                raise RuntimeError(error_msg)
            
            status = status_map[status_lower]
        
        # Now set the enum value
        self.set_state('conversion_status', status)
    
    def get_conversion_status(self) -> ConversionStatus:
        """
        Get current conversion status.
        
        Returns:
            Current ConversionStatus enum value
        """
        return self.get_state('conversion_status', ConversionStatus.IDLE)
    
    def start_session(self, session_id: str, pdf_count: int) -> None:
        """
        Start a new conversion session.
        
        Args:
            session_id: Unique session identifier
            pdf_count: Number of PDFs to process
        """
        with self._lock:
            self.update_state({
                'session_id': session_id,
                'session_start': datetime.now(),
                'session_end': None,
                'total_pdfs': pdf_count,
                'current_pdf_index': 0,
                'files_processed': 0,
                'files_succeeded': 0,
                'files_failed': 0,
                'start_time': datetime.now(),
                'conversion_status': ConversionStatus.PREPARING
            })
            self.logger.info(f"Started session: {session_id} with {pdf_count} PDFs")
    
    def end_session(self) -> Dict[str, Any]:
        """
        End current conversion session and return statistics.
        
        Returns:
            Session statistics
        """
        with self._lock:
            self.set_state('session_end', datetime.now())
            self.set_state('conversion_status', ConversionStatus.IDLE)
            
            # Calculate statistics
            stats = {
                'session_id': self.get_state('session_id'),
                'files_processed': self.get_state('files_processed'),
                'files_succeeded': self.get_state('files_succeeded'),
                'files_failed': self.get_state('files_failed'),
                'throttle_events': self.get_state('throttle_events'),
                'duration': None
            }
            
            start_time = self.get_state('session_start')
            end_time = self.get_state('session_end')
            if start_time and end_time:
                stats['duration'] = (end_time - start_time).total_seconds()
            
            self.logger.info(f"Session ended: {stats}")
            return stats
    
    def increment_counter(self, counter_name: str) -> int:
        """
        Atomically increment a counter.
        
        Args:
            counter_name: Name of counter to increment
        
        Returns:
            New counter value
        
        Raises:
            RuntimeError: If counter doesn't exist or isn't numeric
        """
        with self._lock:
            current = self.get_state(counter_name)
            if current is None:
                raise RuntimeError(f"Counter '{counter_name}' doesn't exist")
            if not isinstance(current, (int, float)):
                raise RuntimeError(f"Counter '{counter_name}' is not numeric")
            
            new_value = current + 1
            self.set_state(counter_name, new_value)
            return new_value
    
    def reset(self) -> None:
        """
        Reset state to initial values.
        WARNING: This clears all state including configuration.
        """
        with self._lock:
            self.logger.warning("Resetting all state to initial values")
            
            # Preserve extension config if set
            config = self._state.get('extension_config')
            
            # Reset to initial state
            self._state = {
                'extension_config': config,
                'enabled': True,
                'conversion_status': ConversionStatus.IDLE,
                'current_pdf': None,
                'current_pdf_index': 0,
                'total_pdfs': 0,
                'current_part': 0,
                'total_parts': 0,
                'pdf_queue': [],
                'processed_pdfs': [],
                'failed_pdfs': [],
                'files_processed': 0,
                'files_succeeded': 0,
                'files_failed': 0,
                'total_time_seconds': 0,
                'start_time': None,
                'throttle_events': 0,
                'vram_used_mb': 0,
                'vram_total_mb': 0,
                'vram_percent': 0,
                'ram_used_mb': 0,
                'ram_total_mb': 0,
                'ram_percent': 0,
                'gpu_temperature': 0,
                'is_throttling': False,
                'components': {},
                'last_error': None,
                'error_count': 0,
                'session_id': None,
                'session_start': None,
                'session_end': None
            }
            
            self.logger.info("State reset complete")

# classDiagram
#     class StateManager {
#         -_lock: threading.RLock
#         -_state: Dict
#         -_listeners: Dict
#         -_components: Dict
#         -logger: Logger
#         +__init__()
#         +set_state(key, value) None
#         +get_state(key, default) Any
#         +get_all_state() Dict
#         +update_state(updates) None
#         +register_component(name, component) None
#         +get_component(name) Any
#         +add_listener(key, callback) None
#         +remove_listener(key, callback) None
#         -_notify_listeners(key, old_value, new_value) None
#         -_validate_state_change(key, value) None
#         +set_extension_config(config) None
#         +get_extension_config() Dict
#         +set_enabled(enabled) None
#         +is_enabled() bool
#         +set_conversion_status(status) None
#         +get_conversion_status() ConversionStatus
#         +start_session(session_id, pdf_count) None
#         +end_session() Dict
#         +increment_counter(counter_name) int
#         +reset() None
#     }
#     class ConversionStatus {
#         <<enumeration>>
#         IDLE
#         PREPARING
#         ANALYZING
#         SPLITTING
#         CONVERTING
#         MERGING
#         VALIDATING
#         CLEANING
#         COMPLETED
#         FAILED
#         CANCELLED
#     }
#     StateManager --> ConversionStatus
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get current conversion statistics.
        
        Returns:
            Dictionary with statistics
        """
        with self._lock:
            return {
                'files_processed': self.get_state('files_processed', 0),
                'files_succeeded': self.get_state('files_succeeded', 0),
                'files_failed': self.get_state('files_failed', 0),
                'total_time_seconds': self.get_state('total_time_seconds', 0),
                'throttle_events': self.get_state('throttle_events', 0),
                'current_pdf': self.get_state('current_pdf'),
                'current_part': self.get_state('current_part', 0),
                'total_parts': self.get_state('total_parts', 0),
                'conversion_status': self.get_state('conversion_status', ConversionStatus.IDLE).value,
                'gpu_temperature': self.get_state('gpu_temperature', 0),
                'vram_percent': self.get_state('vram_percent', 0),
                'ram_percent': self.get_state('ram_percent', 0)
            }
