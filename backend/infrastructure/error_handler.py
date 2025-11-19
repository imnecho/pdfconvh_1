# PURPOSE:      Error handler for PDF to Markdown Converter - FAIL FAST error handling with detailed diagnostics
# DEPENDENCIES: logging, traceback, typing, datetime, pathlib
# VERSION:      1.0.0
# DATE/TIME:    2025-01-XX XX:XX:XX
# DIRECTORY:    extensions/pdf_to_markdown_converter/script_files/script_infrastructure/
# NAME OF FILE: error_handler.py
# ENVIRONMENT:  text-generation-webui environment
# TOOL:         Python

# sequenceDiagram
#     participant Component
#     participant ErrorHandler
#     participant Logger
#     participant StateManager
#     Component->>ErrorHandler: handle_error(error, context)
#     ErrorHandler->>ErrorHandler: classify_error()
#     ErrorHandler->>Logger: log_error_details()
#     ErrorHandler->>StateManager: update_error_state()
#     ErrorHandler-->>Component: raise enhanced_error
#     Component->>ErrorHandler: validate_operation(operation)
#     ErrorHandler->>ErrorHandler: check_preconditions()
#     ErrorHandler-->>Component: validation_result

# flowchart TD
#     Start[Error Occurs] --> Capture[Capture error details]
#     Capture --> Classify[Classify error type]
#     Classify --> Critical{Is Critical?}
#     Critical -->|Yes| LogCritical[Log CRITICAL level]
#     Critical -->|No| LogError[Log ERROR level]
#     LogCritical --> EnhanceError[Add context and diagnostics]
#     LogError --> EnhanceError
#     EnhanceError --> UpdateState[Update state manager]
#     UpdateState --> CheckCleanup{Is Cleanup Error?}
#     CheckCleanup -->|Yes| LogOnly[Log warning only]
#     CheckCleanup -->|No| FailFast[FAIL FAST - Raise error]
#     LogOnly --> Continue[Continue operation]
#     FailFast --> Stop[STOP execution]

# --- CHANGELOG (latest 10 changes) ---
# [25.01.XX] Initial creation with FAIL FAST philosophy

import logging
import traceback
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple, Callable
from enum import Enum

class ErrorCategory(Enum):
    """Error categories for classification"""
    CONFIGURATION = "configuration"
    API_CONNECTION = "api_connection"
    PDF_PROCESSING = "pdf_processing"
    LLM_CALL = "llm_call"
    FILE_SYSTEM = "file_system"
    VALIDATION = "validation"
    GPU_MONITORING = "gpu_monitoring"
    MERGE = "merge"
    CLEANUP = "cleanup"  # Special case - log only
    SYSTEM = "system"

class ErrorSeverity(Enum):
    """Error severity levels"""
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"

class ErrorHandler:
    """
    Centralized error handling for PDF to Markdown Converter.
    FAIL FAST philosophy - NO graceful degradation except for cleanup.
    """
    
    def __init__(self, state_manager=None):
        """
        Initialize ErrorHandler.
        
        Args:
            state_manager: Optional StateManager instance for error tracking
        """
        self.logger = logging.getLogger(__name__)
        self.state_manager = state_manager
        
        # Error history for session
        self.error_history: List[Dict[str, Any]] = []
        
        # Error messages with detailed diagnostics
        self.error_templates = {
            ErrorCategory.CONFIGURATION: {
                'message': "Configuration Error: {details}",
                'diagnostics': [
                    "Check config.json exists and is valid JSON",
                    "Verify all required fields are present",
                    "Check directory permissions",
                    "Run ConfigManager.validate_config() for detailed validation"
                ]
            },
            ErrorCategory.API_CONNECTION: {
                'message': "Cannot connect to TGW API: {details}",
                'diagnostics': [
                    "Verify text-generation-webui is running",
                    "Check that --api flag was used when starting TGW",
                    "Verify API is accessible at http://127.0.0.1:5000",
                    "Check firewall settings if running on different machine",
                    "Test with: curl http://127.0.0.1:5000/v1/models"
                ]
            },
            ErrorCategory.PDF_PROCESSING: {
                'message': "PDF Processing Error: {details}",
                'diagnostics': [
                    "Verify PDF file exists and is readable",
                    "Check PDF is not corrupted",
                    "Ensure sufficient disk space for temporary files",
                    "Try opening PDF in standard reader to verify",
                    "Check file permissions"
                ]
            },
            ErrorCategory.LLM_CALL: {
                'message': "LLM API Call Failed: {details}",
                'diagnostics': [
                    "Check if model is loaded in TGW",
                    "Verify model has sufficient context window",
                    "Check VRAM availability",
                    "Verify API endpoint is correct",
                    "Check request timeout settings",
                    "Review prompt size vs model limits"
                ]
            },
            ErrorCategory.FILE_SYSTEM: {
                'message': "File System Error: {details}",
                'diagnostics': [
                    "Check directory exists and is writable",
                    "Verify sufficient disk space",
                    "Check file permissions",
                    "Ensure path is not too long (OS limit)",
                    "Check for special characters in path"
                ]
            },
            ErrorCategory.VALIDATION: {
                'message': "Validation Failed: {details}",
                'diagnostics': [
                    "Check merge validation settings in config",
                    "Review page count mismatch details",
                    "Review character count mismatch details",
                    "Verify all partial conversions completed",
                    "Check for LLM response truncation"
                ]
            },
            ErrorCategory.GPU_MONITORING: {
                'message': "GPU Monitoring Error: {details}",
                'diagnostics': [
                    "Verify NVIDIA drivers are installed",
                    "Check nvidia-smi command works",
                    "Verify pynvml package is installed correctly",
                    "Check GPU is RTX 3090 Ti as expected",
                    "USER SAFETY: Cannot proceed without temperature monitoring"
                ]
            },
            ErrorCategory.MERGE: {
                'message': "Merge Validation Failed: {details}",
                'diagnostics': [
                    "Expected vs Actual page counts",
                    "Expected vs Actual character counts",
                    "Check partial file integrity",
                    "Review conversion logs for truncation",
                    "Verify all parts were processed"
                ]
            },
            ErrorCategory.CLEANUP: {
                'message': "Cleanup Warning (non-fatal): {details}",
                'diagnostics': [
                    "Temporary files may remain in temp directory",
                    "Manual cleanup may be required",
                    "Check temp directory permissions",
                    "This does not affect conversion results"
                ]
            },
            ErrorCategory.SYSTEM: {
                'message': "System Error: {details}",
                'diagnostics': [
                    "Check Python version compatibility",
                    "Verify all dependencies installed",
                    "Review system logs",
                    "Check available memory",
                    "Restart TGW if necessary"
                ]
            }
        }
        
        self.logger.info("ErrorHandler initialized with FAIL FAST philosophy")
    
    def handle_error(self, 
                    error: Exception, 
                    category: ErrorCategory,
                    context: Optional[Dict[str, Any]] = None,
                    severity: ErrorSeverity = ErrorSeverity.ERROR) -> None:
        """
        Handle an error with full diagnostics.
        FAIL FAST except for cleanup errors.
        
        Args:
            error: The exception that occurred
            category: Error category for classification
            context: Additional context information
            severity: Error severity level
        
        Raises:
            RuntimeError: Enhanced error with full diagnostics (except for cleanup)
        """
        # Build error details
        error_details = {
            'timestamp': datetime.now().isoformat(),
            'category': category.value,
            'severity': severity.value,
            'error_type': type(error).__name__,
            'error_message': str(error),
            'context': context or {},
            'traceback': traceback.format_exc()
        }
        
        # Add to history
        self.error_history.append(error_details)
        
        # Update state manager if available
        if self.state_manager:
            self.state_manager.set_state('last_error', error_details)
            self.state_manager.increment_counter('error_count')
        
        # Get error template
        template = self.error_templates.get(category, {
            'message': "Unknown Error: {details}",
            'diagnostics': ["Check logs for details"]
        })
        
        # Format error message
        formatted_message = template['message'].format(details=str(error))
        
        # Build diagnostic message
        diagnostic_msg = self._build_diagnostic_message(
            formatted_message,
            template['diagnostics'],
            error_details
        )
        
        # Special handling for cleanup errors - LOG ONLY
        if category == ErrorCategory.CLEANUP:
            self.logger.warning(diagnostic_msg)
            self.logger.warning("Cleanup failed but conversion completed successfully")
            return  # Don't raise, just log
        
        # Log based on severity
        if severity == ErrorSeverity.CRITICAL:
            self.logger.critical(diagnostic_msg)
            # Also print to console for immediate visibility
            print(f"\n{'='*60}")
            print(f"CRITICAL ERROR: {formatted_message}")
            print(f"{'='*60}\n")
        elif severity == ErrorSeverity.ERROR:
            self.logger.error(diagnostic_msg)
        else:
            self.logger.warning(diagnostic_msg)
        
        # FAIL FAST - Raise enhanced error
        raise RuntimeError(diagnostic_msg)
    
    def _build_diagnostic_message(self, 
                                 message: str, 
                                 diagnostics: List[str],
                                 details: Dict[str, Any]) -> str:
        """
        Build detailed diagnostic message.
        
        Args:
            message: Main error message
            diagnostics: List of diagnostic suggestions
            details: Error details dictionary
        
        Returns:
            Formatted diagnostic message
        """
        lines = [
            "\n" + "="*60,
            f"ERROR: {message}",
            "="*60,
            "\nDIAGNOSTICS:",
        ]
        
        for i, diagnostic in enumerate(diagnostics, 1):
            lines.append(f"  {i}. {diagnostic}")
        
        lines.extend([
            "\nDETAILS:",
            f"  Timestamp: {details['timestamp']}",
            f"  Category: {details['category']}",
            f"  Severity: {details['severity']}",
            f"  Error Type: {details['error_type']}",
        ])
        
        if details.get('context'):
            lines.append("\nCONTEXT:")
            for key, value in details['context'].items():
                lines.append(f"  {key}: {value}")
        
        lines.extend([
            "\nTRACEBACK:",
            details['traceback'],
            "\nACTION REQUIRED:",
            "  Fix the issue above before continuing.",
            "  This error was not handled gracefully (FAIL FAST policy).",
            "="*60
        ])
        
        return "\n".join(lines)
    
    def validate_preconditions(self, checks: Dict[str, Tuple[Callable, str]]) -> None:
        """
        Validate preconditions before operation.
        FAIL FAST if any check fails.
        
        Args:
            checks: Dictionary of check_name: (check_function, error_message)
        
        Raises:
            RuntimeError: If any precondition fails
        """
        self.logger.debug(f"Validating {len(checks)} preconditions")
        
        failed_checks = []
        
        for check_name, (check_func, error_msg) in checks.items():
            try:
                result = check_func()
                if not result:
                    failed_checks.append(f"{check_name}: {error_msg}")
            except Exception as e:
                failed_checks.append(f"{check_name}: {str(e)}")
        
        if failed_checks:
            error_msg = "Precondition validation failed:\n" + "\n".join(f"  - {c}" for c in failed_checks)
            self.handle_error(
                RuntimeError(error_msg),
                ErrorCategory.VALIDATION,
                {'checks_failed': failed_checks},
                ErrorSeverity.ERROR
            )
        
        self.logger.debug("All preconditions passed")
    
    def validate_api_response(self, response: Any, expected_fields: List[str]) -> None:
        """
        Validate API response has expected structure.
        FAIL FAST if validation fails.
        
        Args:
            response: API response object
            expected_fields: List of expected field names
        
        Raises:
            RuntimeError: If response is invalid
        """
        if not response:
            self.handle_error(
                RuntimeError("Empty API response"),
                ErrorCategory.API_CONNECTION,
                {'expected_fields': expected_fields}
            )
        
        if isinstance(response, dict):
            missing_fields = [f for f in expected_fields if f not in response]
            if missing_fields:
                self.handle_error(
                    RuntimeError(f"Missing response fields: {missing_fields}"),
                    ErrorCategory.API_CONNECTION,
                    {
                        'response_keys': list(response.keys()),
                        'expected_fields': expected_fields,
                        'missing_fields': missing_fields
                    }
                )
    
    def assert_path_accessible(self, path: Path, mode: str = 'r') -> None:
        """
        Assert that a path is accessible with given mode.
        FAIL FAST if not accessible.
        
        Args:
            path: Path to check
            mode: Access mode ('r', 'w', 'x')
        
        Raises:
            RuntimeError: If path is not accessible
        """
        path = Path(path)
        
        if mode == 'r':
            if not path.exists():
                self.handle_error(
                    FileNotFoundError(f"Path does not exist: {path}"),
                    ErrorCategory.FILE_SYSTEM,
                    {'path': str(path), 'mode': mode}
                )
            if not path.is_file() and not path.is_dir():
                self.handle_error(
                    RuntimeError(f"Path is neither file nor directory: {path}"),
                    ErrorCategory.FILE_SYSTEM,
                    {'path': str(path), 'mode': mode}
                )
        
        elif mode == 'w':
            parent = path.parent if path.is_file() or not path.exists() else path
            if not parent.exists():
                try:
                    parent.mkdir(parents=True, exist_ok=True)
                except Exception as e:
                    self.handle_error(
                        RuntimeError(f"Cannot create directory: {parent}"),
                        ErrorCategory.FILE_SYSTEM,
                        {'path': str(parent), 'mode': mode, 'error': str(e)}
                    )
            
            # Test write permission
            test_file = parent / f".test_write_{datetime.now().timestamp()}"
            try:
                test_file.touch()
                test_file.unlink()
            except Exception as e:
                self.handle_error(
                    RuntimeError(f"No write permission: {parent}"),
                    ErrorCategory.FILE_SYSTEM,
                    {'path': str(parent), 'mode': mode, 'error': str(e)}
                )
    
    def wrap_cleanup(self, cleanup_func: Callable, *args, **kwargs) -> bool:
        """
        Special wrapper for cleanup operations.
        Logs errors but doesn't raise (exception to FAIL FAST).
        
        Args:
            cleanup_func: Cleanup function to execute
            *args: Positional arguments for cleanup_func
            **kwargs: Keyword arguments for cleanup_func
        
        Returns:
            True if cleanup succeeded, False otherwise
        """
        try:
            cleanup_func(*args, **kwargs)
            return True
        except Exception as e:
            # Special case - log only, don't raise
            self.logger.warning(f"Cleanup operation failed: {str(e)}")
            self.logger.warning(f"Cleanup function: {cleanup_func.__name__}")
            self.logger.warning("This is non-fatal - conversion results are not affected")
            
            # Still track in error history
            error_details = {
                'timestamp': datetime.now().isoformat(),
                'category': ErrorCategory.CLEANUP.value,
                'severity': ErrorSeverity.WARNING.value,
                'error_type': type(e).__name__,
                'error_message': str(e),
                'function': cleanup_func.__name__,
                'traceback': traceback.format_exc()
            }
            self.error_history.append(error_details)
            
            return False
    
    def get_error_summary(self) -> Dict[str, Any]:
        """
        Get summary of errors in current session.
        
        Returns:
            Error summary dictionary
        """
        summary = {
            'total_errors': len(self.error_history),
            'by_category': {},
            'by_severity': {},
            'cleanup_warnings': 0
        }
        
        for error in self.error_history:
            category = error['category']
            severity = error['severity']
            
            summary['by_category'][category] = summary['by_category'].get(category, 0) + 1
            summary['by_severity'][severity] = summary['by_severity'].get(severity, 0) + 1
            
            if category == ErrorCategory.CLEANUP.value:
                summary['cleanup_warnings'] += 1
        
        return summary
    
    def clear_error_history(self) -> None:
        """Clear error history for new session."""
        self.error_history.clear()
        if self.state_manager:
            self.state_manager.set_state('last_error', None)
            self.state_manager.set_state('error_count', 0)
        self.logger.debug("Error history cleared")

# classDiagram
#     class ErrorHandler {
#         -logger: Logger
#         -state_manager: StateManager
#         -error_history: List[Dict]
#         -error_templates: Dict
#         +__init__(state_manager)
#         +handle_error(error, category, context, severity) None
#         -_build_diagnostic_message(message, diagnostics, details) str
#         +validate_preconditions(checks) None
#         +validate_api_response(response, expected_fields) None
#         +assert_path_accessible(path, mode) None
#         +wrap_cleanup(cleanup_func, args, kwargs) bool
#         +get_error_summary() Dict
#         +clear_error_history() None
#     }
#     class ErrorCategory {
#         <<enumeration>>
#         CONFIGURATION
#         API_CONNECTION
#         PDF_PROCESSING
#         LLM_CALL
#         FILE_SYSTEM
#         VALIDATION
#         GPU_MONITORING
#         MERGE
#         CLEANUP
#         SYSTEM
#     }
#     class ErrorSeverity {
#         <<enumeration>>
#         WARNING
#         ERROR
#         CRITICAL
#     }
#     ErrorHandler --> ErrorCategory
#     ErrorHandler --> ErrorSeverity
#     ErrorHandler --> StateManager