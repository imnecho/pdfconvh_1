# PURPOSE: Monitor RTX 3090 Ti GPU temperature, VRAM, and system RAM for throttling control
# DEPENDENCIES: nvidia-ml-py==12.535.133, psutil==5.9.6, Python 3.10+
# VERSION: 1.0.0
# DATE/TIME: 2025-11-01 16:30:00
# DIRECTORY: extensions/pdf_to_markdown_converter/script_files/script_monitoring/
# NAME OF FILE: system_monitor.py
# ENVIRONMENT: text-generation-webui environment (requires NVIDIA GPU with drivers)
# SEQUENCE DIAGRAM:
# sequenceDiagram
#     participant Caller
#     participant SystemMonitor
#     participant NVML
#     participant psutil
#     Caller->>SystemMonitor: __init__(config_manager)
#     SystemMonitor->>SystemMonitor: store_config
#     Caller->>SystemMonitor: initialize_nvidia_smi()
#     SystemMonitor->>NVML: nvmlInit()
#     NVML-->>SystemMonitor: success/error
#     SystemMonitor->>NVML: find RTX 3090 Ti
#     NVML-->>SystemMonitor: device_handle
#     SystemMonitor-->>Caller: initialized
#     Caller->>SystemMonitor: get_gpu_temperature()
#     SystemMonitor->>NVML: nvmlDeviceGetTemperature()
#     NVML-->>SystemMonitor: temperature_celsius
#     SystemMonitor-->>Caller: float
#     Caller->>SystemMonitor: get_vram_usage()
#     SystemMonitor->>NVML: nvmlDeviceGetMemoryInfo()
#     NVML-->>SystemMonitor: memory_info
#     SystemMonitor-->>Caller: dict
#     Caller->>SystemMonitor: get_ram_usage()
#     SystemMonitor->>psutil: virtual_memory()
#     psutil-->>SystemMonitor: memory_stats
#     SystemMonitor-->>Caller: dict
#     Caller->>SystemMonitor: get_all_metrics()
#     SystemMonitor->>SystemMonitor: get_gpu_temperature()
#     SystemMonitor->>SystemMonitor: get_vram_usage()
#     SystemMonitor->>SystemMonitor: get_ram_usage()
#     SystemMonitor-->>Caller: complete_metrics_dict
#     Caller->>SystemMonitor: cleanup()
#     SystemMonitor->>NVML: nvmlShutdown()
#     NVML-->>SystemMonitor: success
#     SystemMonitor-->>Caller: cleaned_up
#
# FLOWCHART DIAGRAM:
# flowchart TD
#     Start[Initialize SystemMonitor] --> LoadConfig[Load Configuration]
#     LoadConfig --> SetDefaults[Set Default Values]
#     SetDefaults --> ReadyState[Ready State - Not Initialized]
#     ReadyState --> InitCall[initialize_nvidia_smi called]
#     InitCall --> NVMLInit[nvmlInit]
#     NVMLInit --> CheckInit{NVML Init Success?}
#     CheckInit -->|No| FailInit[FAIL: Cannot initialize NVIDIA]
#     CheckInit -->|Yes| CountDevices[Get device count]
#     CountDevices --> CheckCount{Devices > 0?}
#     CheckCount -->|No| FailNoGPU[FAIL: No NVIDIA GPUs found]
#     CheckCount -->|Yes| FindTarget[Search for RTX 3090 Ti]
#     FindTarget --> CheckFound{RTX 3090 Ti Found?}
#     CheckFound -->|No| FailNotFound[FAIL: RTX 3090 Ti not detected]
#     CheckFound -->|Yes| StoreHandle[Store device handle]
#     StoreHandle --> Initialized[System Initialized]
#     Initialized --> MonitorLoop[Monitoring Active]
#     MonitorLoop --> GetTemp[get_gpu_temperature]
#     GetTemp --> QueryNVML[nvmlDeviceGetTemperature]
#     QueryNVML --> CheckTempError{Query Success?}
#     CheckTempError -->|No| RaiseError[Raise RuntimeError]
#     CheckTempError -->|Yes| ReturnTemp[Return temperature]
#     MonitorLoop --> GetVRAM[get_vram_usage]
#     GetVRAM --> QueryMemory[nvmlDeviceGetMemoryInfo]
#     QueryMemory --> CheckMemError{Query Success?}
#     CheckMemError -->|No| RaiseError
#     CheckMemError -->|Yes| CalcVRAM[Calculate usage percentages]
#     CalcVRAM --> ReturnVRAM[Return VRAM dict]
#     MonitorLoop --> GetRAM[get_ram_usage]
#     GetRAM --> QueryPsutil[psutil.virtual_memory]
#     QueryPsutil --> CheckRAMError{Query Success?}
#     CheckRAMError -->|No| RaiseError
#     CheckRAMError -->|Yes| FormatRAM[Format RAM dict]
#     FormatRAM --> ReturnRAM[Return RAM dict]
#     MonitorLoop --> GetAll[get_all_metrics]
#     GetAll --> CombineMetrics[Combine all metrics]
#     CombineMetrics --> ReturnAll[Return complete dict]
#     MonitorLoop --> Cleanup[cleanup called]
#     Cleanup --> NVMLShutdown[nvmlShutdown]
#     NVMLShutdown --> End[System Monitor Terminated]
#     FailInit --> End
#     FailNoGPU --> End
#     FailNotFound --> End
#     RaiseError --> End
#
# --- CHANGELOG (latest 10 changes) ---
# [25.11.01] Initial creation - RTX 3090 Ti specific monitoring system
# [25.11.01] Implemented FAIL FAST philosophy - no fallbacks or graceful degradation
# [25.11.01] Added comprehensive error handling with descriptive messages
# [25.11.01] Implemented JigSaw coding - portable monitoring module
# [25.11.01] Added statistics tracking for monitoring calls
# [25.11.01] Implemented automatic RTX 3090 Ti detection by name
# [25.11.01] Added VRAM and RAM monitoring alongside GPU temperature
# [25.11.01] Created get_all_metrics for single-call comprehensive monitoring
# [25.11.01] Added cleanup method for proper NVML shutdown
# [25.11.01] Added extensive logging for debugging and troubleshooting

import logging
import time
from typing import Dict, Any, Optional
from dataclasses import dataclass

try:
    import pynvml
    NVML_AVAILABLE = True
except ImportError:
    NVML_AVAILABLE = False
    
try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False


@dataclass
class MonitoringStats:
    """Statistics for monitoring operations"""
    total_temp_checks: int = 0
    total_vram_checks: int = 0
    total_ram_checks: int = 0
    total_errors: int = 0
    last_check_time: Optional[float] = None
    avg_check_duration: float = 0.0


class SystemMonitor:
    """
    Monitors RTX 3090 Ti GPU temperature, VRAM usage, and system RAM.
    Designed for throttling control in GPU-intensive tasks.
    
    This module implements JigSaw coding philosophy:
    - Portable: Can be used in any project requiring GPU monitoring
    - Independent: Only depends on config_manager for settings
    - Project-agnostic: No assumptions about parent project structure
    
    Error handling philosophy:
    - FAIL FAST: No fallbacks or graceful degradation
    - Clear errors: Descriptive messages explain what's wrong
    - No silent failures: All errors are raised immediately
    """
    
    # classDiagram
    #     class SystemMonitor {
    #         -config_manager: ConfigManager
    #         -logger: Logger
    #         -device_handle: nvmlDevice
    #         -device_name: str
    #         -device_index: int
    #         -initialized: bool
    #         -stats: MonitoringStats
    #         +__init__(config_manager)
    #         +initialize_nvidia_smi() None
    #         +get_gpu_temperature() float
    #         +get_vram_usage() Dict
    #         +get_ram_usage() Dict
    #         +get_all_metrics() Dict
    #         +is_initialized() bool
    #         +get_device_info() Dict
    #         +get_statistics() Dict
    #         +cleanup() None
    #         -_find_rtx_3090_ti() tuple
    #         -_validate_nvml_available() None
    #         -_validate_psutil_available() None
    #     }
    #     class ConfigManager {
    #         +get_config() Dict
    #     }
    #     class MonitoringStats {
    #         +total_temp_checks: int
    #         +total_vram_checks: int
    #         +total_ram_checks: int
    #         +total_errors: int
    #         +last_check_time: float
    #         +avg_check_duration: float
    #     }
    #     SystemMonitor --> ConfigManager
    #     SystemMonitor --> MonitoringStats
    
    def __init__(self, config_manager):
        """
        Initialize system monitor with configuration.
        
        Args:
            config_manager: ConfigManager instance for accessing configuration
        
        Note:
            Does not initialize NVML yet - call initialize_nvidia_smi() explicitly
        """
        self.logger = logging.getLogger(__name__)
        self.config_manager = config_manager
        self.config = config_manager.get_config()
        
        # Device state
        self.device_handle = None
        self.device_name = None
        self.device_index = None
        self.initialized = False
        
        # Statistics
        self.stats = MonitoringStats()
        
        # Target GPU from config
        self.target_gpu = self.config.get('monitoring', {}).get('gpu_target', 'RTX 3090 Ti')
        
        self.logger.info(f"SystemMonitor created - Target GPU: {self.target_gpu}")
    
    def _validate_nvml_available(self) -> None:
        """
        Validate that NVML (nvidia-ml-py) is available.
        
        Raises:
            RuntimeError: If nvidia-ml-py is not installed
        """
        if not NVML_AVAILABLE:
            error_msg = """
CRITICAL ERROR: nvidia-ml-py package not installed

The system monitor requires nvidia-ml-py to access NVIDIA GPU information.

SOLUTION:
1. Install the package: pip install nvidia-ml-py==12.535.133
2. Restart text-generation-webui
3. Ensure NVIDIA drivers are installed and working

DEBUGGING:
- Check if 'nvidia-smi' command works in terminal
- Verify NVIDIA drivers are installed: nvidia-smi --query-gpu=driver_version --format=csv
- If drivers are missing, install NVIDIA GPU drivers for your system
            """
            self.logger.error(error_msg)
            raise RuntimeError("nvidia-ml-py package not available - cannot monitor GPU")
    
    def _validate_psutil_available(self) -> None:
        """
        Validate that psutil is available for RAM monitoring.
        
        Raises:
            RuntimeError: If psutil is not installed
        """
        if not PSUTIL_AVAILABLE:
            error_msg = """
CRITICAL ERROR: psutil package not installed

The system monitor requires psutil to monitor system RAM usage.

SOLUTION:
1. Install the package: pip install psutil==5.9.6
2. Restart text-generation-webui

DEBUGGING:
- Check Python environment has psutil: python -c "import psutil; print(psutil.__version__)"
            """
            self.logger.error(error_msg)
            raise RuntimeError("psutil package not available - cannot monitor RAM")
    
    def initialize_nvidia_smi(self) -> None:
        """
        Initialize NVIDIA Management Library (NVML) and detect RTX 3090 Ti.
        
        This method must be called before any GPU monitoring operations.
        
        Raises:
            RuntimeError: If NVML cannot be initialized
            RuntimeError: If no NVIDIA GPUs are detected
            RuntimeError: If RTX 3090 Ti is not found
            RuntimeError: If nvidia-ml-py is not installed
        
        Side Effects:
            - Initializes NVML library
            - Sets self.device_handle
            - Sets self.device_name
            - Sets self.device_index
            - Sets self.initialized = True
        """
        self.logger.info("Initializing NVIDIA SMI...")
        
        # Validate dependencies
        self._validate_nvml_available()
        
        try:
            # Initialize NVML
            pynvml.nvmlInit()
            self.logger.info("✓ NVML initialized successfully")
            
            # Get device count
            device_count = pynvml.nvmlDeviceGetCount()
            self.logger.info(f"✓ Detected {device_count} NVIDIA GPU(s)")
            
            if device_count == 0:
                error_msg = """
CRITICAL ERROR: No NVIDIA GPUs detected

POSSIBLE CAUSES:
1. No NVIDIA GPU installed in system
2. NVIDIA drivers not installed or not working
3. GPU not properly seated in PCIe slot
4. GPU disabled in BIOS

SOLUTION:
1. Verify GPU is physically installed
2. Check NVIDIA drivers: nvidia-smi
3. Install/update NVIDIA drivers if needed
4. Check BIOS settings for GPU

DEBUGGING:
- Run: nvidia-smi
- If command not found, install NVIDIA drivers
- If command fails, drivers may be corrupted
                """
                self.logger.error(error_msg)
                raise RuntimeError("No NVIDIA GPUs found in system")
            
            # Find RTX 3090 Ti
            device_index, device_handle = self._find_rtx_3090_ti()
            
            # Store device information
            self.device_handle = device_handle
            self.device_index = device_index
            self.device_name = pynvml.nvmlDeviceGetName(device_handle)
            self.initialized = True
            
            self.logger.info(f"✅ SystemMonitor initialized - Device: {self.device_name} (Index: {device_index})")
            
        except pynvml.NVMLError as e:
            error_msg = f"""
CRITICAL ERROR: NVML initialization failed

Error: {str(e)}

POSSIBLE CAUSES:
1. NVIDIA drivers not properly installed
2. Incompatible driver version
3. GPU in error state
4. Insufficient permissions to access GPU

SOLUTION:
1. Update NVIDIA drivers to latest version
2. Restart system
3. Run nvidia-smi to check GPU status
4. Check system logs for GPU errors

DEBUGGING:
- NVML Error Code: {e}
- Try running nvidia-smi manually
- Check dmesg for NVIDIA driver errors (Linux)
- Check Event Viewer for NVIDIA errors (Windows)
            """
            self.logger.error(error_msg)
            raise RuntimeError(f"NVML initialization failed: {e}")
    
    def _find_rtx_3090_ti(self) -> tuple:
        """
        Find RTX 3090 Ti GPU in system by name matching.
        
        Returns:
            tuple: (device_index, device_handle)
        
        Raises:
            RuntimeError: If RTX 3090 Ti is not found
        """
        device_count = pynvml.nvmlDeviceGetCount()
        
        # Search for target GPU
        for i in range(device_count):
            handle = pynvml.nvmlDeviceGetHandleByIndex(i)
            name = pynvml.nvmlDeviceGetName(handle)
            
            self.logger.info(f"Checking GPU {i}: {name}")
            
            # Check if this is our target GPU
            if self.target_gpu in name:
                self.logger.info(f"✓ Found target GPU: {name}")
                return i, handle
        
        # Target GPU not found
        available_gpus = []
        for i in range(device_count):
            handle = pynvml.nvmlDeviceGetHandleByIndex(i)
            name = pynvml.nvmlDeviceGetName(handle)
            available_gpus.append(f"  [{i}] {name}")
        
        error_msg = f"""
CRITICAL ERROR: {self.target_gpu} not detected

This system is configured to use {self.target_gpu} for monitoring,
but this GPU was not found in the system.

Available GPUs:
{chr(10).join(available_gpus)}

SOLUTIONS:
1. If you have {self.target_gpu}, check if it's properly installed
2. If you have a different GPU, update config.json:
   - Change "gpu_target" to match your GPU name exactly
   - Example: "gpu_target": "RTX 4090"
3. Ensure GPU is enabled in BIOS
4. Check PCIe connection

DEBUGGING:
- Run: nvidia-smi
- Verify your GPU name from nvidia-smi output
- Update gpu_target in config.json to match exactly
        """
        self.logger.error(error_msg)
        raise RuntimeError(f"{self.target_gpu} not found in system")
    
    def get_gpu_temperature(self) -> float:
        """
        Get current GPU temperature in Celsius.
        
        Returns:
            float: GPU temperature in degrees Celsius
        
        Raises:
            RuntimeError: If monitor not initialized
            RuntimeError: If temperature query fails
        """
        if not self.initialized:
            raise RuntimeError("SystemMonitor not initialized - call initialize_nvidia_smi() first")
        
        start_time = time.time()
        
        try:
            # Query GPU temperature
            temp = pynvml.nvmlDeviceGetTemperature(
                self.device_handle,
                pynvml.NVML_TEMPERATURE_GPU
            )
            
            # Update statistics
            self.stats.total_temp_checks += 1
            self.stats.last_check_time = time.time()
            
            check_duration = time.time() - start_time
            self._update_avg_check_duration(check_duration)
            
            return float(temp)
            
        except pynvml.NVMLError as e:
            self.stats.total_errors += 1
            error_msg = f"""
ERROR: Failed to read GPU temperature

Error: {str(e)}

POSSIBLE CAUSES:
1. GPU entered error state
2. Driver communication lost
3. GPU overheating and shut down

IMMEDIATE ACTIONS:
1. Check nvidia-smi for GPU status
2. Verify GPU is responding
3. Check system logs for GPU errors
4. Consider restarting system if GPU unresponsive

DEBUGGING:
- NVML Error: {e}
- Device Handle: {self.device_handle}
- Last successful check: {self.stats.last_check_time}
            """
            self.logger.error(error_msg)
            raise RuntimeError(f"Failed to read GPU temperature: {e}")
    
    def get_vram_usage(self) -> Dict[str, Any]:
        """
        Get current VRAM (GPU memory) usage.
        
        Returns:
            dict: {
                'used_mb': float,       # Used VRAM in megabytes
                'total_mb': float,      # Total VRAM in megabytes
                'free_mb': float,       # Free VRAM in megabytes
                'percent': float        # Usage percentage (0-100)
            }
        
        Raises:
            RuntimeError: If monitor not initialized
            RuntimeError: If VRAM query fails
        """
        if not self.initialized:
            raise RuntimeError("SystemMonitor not initialized - call initialize_nvidia_smi() first")
        
        start_time = time.time()
        
        try:
            # Query GPU memory info
            mem_info = pynvml.nvmlDeviceGetMemoryInfo(self.device_handle)
            
            # Convert bytes to megabytes
            used_mb = mem_info.used / (1024 * 1024)
            total_mb = mem_info.total / (1024 * 1024)
            free_mb = mem_info.free / (1024 * 1024)
            percent = (mem_info.used / mem_info.total) * 100
            
            # Update statistics
            self.stats.total_vram_checks += 1
            self.stats.last_check_time = time.time()
            
            check_duration = time.time() - start_time
            self._update_avg_check_duration(check_duration)
            
            return {
                'used_mb': round(used_mb, 2),
                'total_mb': round(total_mb, 2),
                'free_mb': round(free_mb, 2),
                'percent': round(percent, 2)
            }
            
        except pynvml.NVMLError as e:
            self.stats.total_errors += 1
            error_msg = f"""
ERROR: Failed to read VRAM usage

Error: {str(e)}

POSSIBLE CAUSES:
1. GPU memory controller error
2. Driver communication lost
3. GPU in error state

IMMEDIATE ACTIONS:
1. Check nvidia-smi for memory status
2. Verify GPU is responding
3. Check for GPU memory errors in logs

DEBUGGING:
- NVML Error: {e}
- Device Handle: {self.device_handle}
- Last successful check: {self.stats.last_check_time}
            """
            self.logger.error(error_msg)
            raise RuntimeError(f"Failed to read VRAM usage: {e}")
    
    def get_ram_usage(self) -> Dict[str, Any]:
        """
        Get current system RAM usage.
        
        Returns:
            dict: {
                'used_mb': float,       # Used RAM in megabytes
                'total_mb': float,      # Total RAM in megabytes
                'available_mb': float,  # Available RAM in megabytes
                'percent': float        # Usage percentage (0-100)
            }
        
        Raises:
            RuntimeError: If psutil not available
            RuntimeError: If RAM query fails
        """
        # Validate psutil availability
        self._validate_psutil_available()
        
        start_time = time.time()
        
        try:
            # Query system memory
            mem = psutil.virtual_memory()
            
            # Convert bytes to megabytes
            used_mb = mem.used / (1024 * 1024)
            total_mb = mem.total / (1024 * 1024)
            available_mb = mem.available / (1024 * 1024)
            percent = mem.percent
            
            # Update statistics
            self.stats.total_ram_checks += 1
            self.stats.last_check_time = time.time()
            
            check_duration = time.time() - start_time
            self._update_avg_check_duration(check_duration)
            
            return {
                'used_mb': round(used_mb, 2),
                'total_mb': round(total_mb, 2),
                'available_mb': round(available_mb, 2),
                'percent': round(percent, 2)
            }
            
        except Exception as e:
            self.stats.total_errors += 1
            error_msg = f"""
ERROR: Failed to read system RAM usage

Error: {str(e)}

POSSIBLE CAUSES:
1. System in critical memory state
2. psutil internal error
3. Permission issues accessing system info

IMMEDIATE ACTIONS:
1. Check system memory with 'free -h' (Linux) or Task Manager (Windows)
2. Verify system is not out of memory
3. Check system logs for memory errors

DEBUGGING:
- Error: {e}
- Last successful check: {self.stats.last_check_time}
            """
            self.logger.error(error_msg)
            raise RuntimeError(f"Failed to read RAM usage: {e}")
    
    def get_all_metrics(self) -> Dict[str, Any]:
        """
        Get all monitoring metrics in a single call.
        
        This is the recommended method for getting comprehensive system state.
        
        Returns:
            dict: {
                'timestamp': float,           # Unix timestamp of reading
                'gpu_temperature_c': float,   # GPU temperature in Celsius
                'vram': dict,                 # VRAM usage (see get_vram_usage)
                'ram': dict,                  # RAM usage (see get_ram_usage)
                'device_name': str,           # GPU device name
                'device_index': int           # GPU device index
            }
        
        Raises:
            RuntimeError: If any metric query fails
        """
        timestamp = time.time()
        
        try:
            metrics = {
                'timestamp': timestamp,
                'gpu_temperature_c': self.get_gpu_temperature(),
                'vram': self.get_vram_usage(),
                'ram': self.get_ram_usage(),
                'device_name': self.device_name,
                'device_index': self.device_index
            }
            
            return metrics
            
        except Exception as e:
            self.logger.error(f"Failed to get complete metrics: {e}")
            raise
    
    def is_initialized(self) -> bool:
        """
        Check if system monitor has been initialized.
        
        Returns:
            bool: True if initialized, False otherwise
        """
        return self.initialized
    
    def get_device_info(self) -> Dict[str, Any]:
        """
        Get GPU device information.
        
        Returns:
            dict: {
                'name': str,           # GPU name
                'index': int,          # Device index
                'initialized': bool    # Initialization status
            }
        """
        return {
            'name': self.device_name if self.device_name else "Not initialized",
            'index': self.device_index if self.device_index is not None else -1,
            'initialized': self.initialized
        }
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get monitoring statistics.
        
        Returns:
            dict: Statistics about monitoring operations
        """
        return {
            'total_temp_checks': self.stats.total_temp_checks,
            'total_vram_checks': self.stats.total_vram_checks,
            'total_ram_checks': self.stats.total_ram_checks,
            'total_errors': self.stats.total_errors,
            'last_check_time': self.stats.last_check_time,
            'avg_check_duration_ms': round(self.stats.avg_check_duration * 1000, 3),
            'device_info': self.get_device_info()
        }
    
    def cleanup(self) -> None:
        """
        Cleanup NVML resources.
        
        Should be called when monitoring is no longer needed.
        Safe to call multiple times.
        """
        if self.initialized:
            try:
                pynvml.nvmlShutdown()
                self.logger.info("✓ NVML shutdown successfully")
                self.initialized = False
                self.device_handle = None
            except pynvml.NVMLError as e:
                self.logger.warning(f"NVML shutdown error (non-critical): {e}")
        else:
            self.logger.debug("SystemMonitor cleanup called but was not initialized")
    
    def _update_avg_check_duration(self, duration: float) -> None:
        """
        Update rolling average of check duration.
        
        Args:
            duration: Duration of last check in seconds
        """
        if self.stats.avg_check_duration == 0.0:
            self.stats.avg_check_duration = duration
        else:
            # Exponential moving average
            alpha = 0.1
            self.stats.avg_check_duration = (
                alpha * duration + (1 - alpha) * self.stats.avg_check_duration
            )
    
    def __del__(self):
        """Destructor to ensure cleanup"""
        self.cleanup()
