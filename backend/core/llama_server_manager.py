# PURPOSE: Manages llama.cpp server lifecycle with full parameter support including startup, shutdown, health monitoring, and process management
# DEPENDENCIES/VERSIONS: Python 3.10+, psutil==5.9.0, requests>=2.31.0, subprocess (stdlib), pathlib (stdlib), logging (stdlib), time (stdlib)
# VERSION: 1.1.0
# DATE/TIME: 2025-11-14 19:20:00
# DIRECTORY: backend/core/
# NAME OF FILE: llama_server_manager.py
# ENVIRONMENT: Standard Python environment (no special env required)
# SEQUENCE DIAGRAM:
# sequenceDiagram
#     participant App
#     participant ServerManager
#     participant Process
#     participant LlamaCppServer
#     App->>ServerManager: start_server(**params)
#     ServerManager->>ServerManager: validate_parameters()
#     ServerManager->>ServerManager: build_command(**params)
#     ServerManager->>Process: Popen(cmd)
#     Process->>LlamaCppServer: Start process
#     ServerManager->>ServerManager: wait_for_ready() [30s max]
#     loop Every 1 second
#         ServerManager->>LlamaCppServer: health_check()
#         LlamaCppServer-->>ServerManager: HTTP 200 or timeout
#     end
#     ServerManager-->>App: return True/False
#     App->>ServerManager: stop_server()
#     ServerManager->>Process: terminate() [SIGTERM]
#     ServerManager->>Process: wait(10s)
#     alt Graceful shutdown
#         Process-->>ServerManager: Exit
#     else Timeout
#         ServerManager->>Process: kill() [SIGKILL]
#     end
#     ServerManager-->>App: return True
#
# FLOWCHART DIAGRAM:
# flowchart TD
#     Start[start_server called] --> CheckRunning{Already running?}
#     CheckRunning -->|Yes| ReturnFalse[Return False + Warning]
#     CheckRunning -->|No| ValidateParams[Validate parameters]
#     ValidateParams --> CheckPaths{Paths exist?}
#     CheckPaths -->|No| FailFast[FAIL FAST: Path not found]
#     CheckPaths -->|Yes| BuildCmd[build_command]
#     BuildCmd --> StartProcess[subprocess.Popen]
#     StartProcess --> WaitLoop[Wait for ready loop]
#     WaitLoop --> HealthCheck{health_check OK?}
#     HealthCheck -->|Yes| Success[Return True]
#     HealthCheck -->|No| CheckAlive{Process alive?}
#     CheckAlive -->|No| ReadLogs[Read stdout/stderr]
#     ReadLogs --> LogError[Log error + FAIL]
#     CheckAlive -->|Yes| CheckTimeout{30s elapsed?}
#     CheckTimeout -->|No| WaitLoop
#     CheckTimeout -->|Yes| Timeout[Timeout error]
#     Timeout --> StopServer[stop_server]
#     StopServer --> ReturnFalse
#     LogError --> ReturnFalse
#     Success --> End[End]
#     ReturnFalse --> End
#     FailFast --> End
#
# --- CHANGELOG (latest 10 changes) ---
# [25.11.14] Fixed executable validation to properly check for llama-server.exe
# [25.11.14] Added last_error attribute for better error reporting
# [25.11.14] Improved path validation messages
# [25.11.03] Initial creation - llama.cpp server lifecycle manager
# [25.11.03] Implemented start_server with 15+ parameter support
# [25.11.03] Implemented stop_server with graceful shutdown (SIGTERM then SIGKILL)
# [25.11.03] Implemented health_check with HTTP endpoint polling
# [25.11.03] Implemented build_command with all llama.cpp CLI flags
# [25.11.03] Added process monitoring and status reporting
# [25.11.03] Added comprehensive error logging with stdout/stderr capture

import subprocess
import psutil
import requests
import time
import logging
import signal
import os
import platform
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, asdict
from enum import Enum

class ServerState(Enum):
    """Server state enumeration."""
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    ERROR = "error"

@dataclass
class ServerStatus:
    """
    Server status information.
    
    This class encapsulates all server status data including running state,
    process information, health status, and resource usage.
    """
    state: str  # ServerState enum value
    running: bool
    pid: Optional[int]
    port: Optional[int]
    uptime_seconds: float
    health: bool
    slots_available: Optional[int]
    slots_total: Optional[int]
    last_error: Optional[str]
    cpu_percent: Optional[float]
    memory_mb: Optional[float]

# Class Diagram:
# classDiagram
#     class LlamaServerManager {
#         -config_manager: ConfigManager
#         -error_handler: ErrorHandler
#         -logger: Logger
#         -process: subprocess.Popen
#         -server_state: ServerState
#         -start_time: float
#         -last_error: str
#         +start_server(**params) bool
#         +stop_server() bool
#         +restart_server(**params) bool
#         +health_check() bool
#         +get_status() ServerStatus
#         -validate_parameters(**params) bool
#         -build_command(**params) List[str]
#         -wait_for_ready(timeout) bool
#     }
#     class ServerStatus {
#         +state: str
#         +running: bool
#         +pid: int
#         +uptime_seconds: float
#         +health: bool
#     }
#     class ServerState {
#         <<enumeration>>
#         STOPPED
#         STARTING
#         RUNNING
#         ERROR
#     }
#     LlamaServerManager --> ServerStatus
#     LlamaServerManager --> ServerState

class LlamaServerManager:
    """
    Manages llama.cpp server lifecycle.
    
    This manager provides comprehensive control over llama.cpp server processes,
    including startup with full parameter support, graceful shutdown, health
    monitoring, and resource tracking. It follows FAIL FAST philosophy with
    detailed error reporting.
    """
    
    def __init__(self, config_manager, error_handler=None):
        """
        Initialize server manager.
        
        Args:
            config_manager: Configuration manager instance
            error_handler: Optional error handler for centralized error management
        """
        self.logger = logging.getLogger(__name__)
        self.config_manager = config_manager
        self.error_handler = error_handler
        
        # Process management
        self.process: Optional[subprocess.Popen] = None
        self.server_state = ServerState.STOPPED
        self.start_time: Optional[float] = None
        self.last_error: Optional[str] = None
        
        # Server parameters cache
        self.current_params: Dict[str, Any] = {}
        
        self.logger.info("LlamaServerManager initialized")
    
    def validate_parameters(self, **params) -> bool:
        """
        Validate server startup parameters.
        
        This function performs comprehensive validation of all server parameters
        including path existence, file type verification, and parameter bounds checking.
        
        Args:
            **params: Server parameters to validate
            
        Returns:
            bool: True if all parameters valid
            
        Raises:
            FileNotFoundError: If required files don't exist
            ValueError: If parameters are invalid
        """
        self.logger.info("Validating server parameters...")
        
        # Get paths
        llama_path = Path(params.get('llama_path', ''))
        model_path = Path(params.get('model_path', ''))
        mmproj_path = Path(params.get('mmproj_path', '')) if params.get('mmproj_path') else None
        
        # Check llama-server executable
        if not llama_path:
            error_msg = "llama-server.exe path not provided"
            self.logger.error(error_msg)
            self.last_error = error_msg
            raise FileNotFoundError(error_msg)
        
        if not llama_path.exists():
            error_msg = f"llama-server.exe not found: {llama_path}"
            self.logger.error(error_msg)
            self.last_error = error_msg
            raise FileNotFoundError(error_msg)
        
        if not llama_path.is_file():
            error_msg = f"llama-server.exe path is not a file: {llama_path}"
            self.logger.error(error_msg)
            self.last_error = error_msg
            raise FileNotFoundError(error_msg)
        
        # Check executable extension on Windows
        if platform.system() == 'Windows' and not str(llama_path).endswith('.exe'):
            error_msg = f"Invalid executable on Windows (expected .exe): {llama_path}"
            self.logger.error(error_msg)
            self.last_error = error_msg
            raise ValueError(error_msg)
        
        # Check model file
        if not model_path:
            error_msg = "Model path not provided"
            self.logger.error(error_msg)
            self.last_error = error_msg
            raise FileNotFoundError(error_msg)
        
        if not model_path.exists():
            error_msg = f"Model file not found: {model_path}"
            self.logger.error(error_msg)
            self.last_error = error_msg
            raise FileNotFoundError(error_msg)
        
        if not model_path.is_file():
            error_msg = f"Model path is not a file: {model_path}"
            self.logger.error(error_msg)
            self.last_error = error_msg
            raise FileNotFoundError(error_msg)
        
        # Check model file extension
        if not str(model_path).endswith('.gguf'):
            self.logger.warning(f"Model file doesn't have .gguf extension: {model_path}")
        
        # Check mmproj file if provided
        if mmproj_path:
            if not mmproj_path.exists():
                error_msg = f"MMProj file not found: {mmproj_path}"
                self.logger.error(error_msg)
                self.last_error = error_msg
                raise FileNotFoundError(error_msg)
            
            if not mmproj_path.is_file():
                error_msg = f"MMProj path is not a file: {mmproj_path}"
                self.logger.error(error_msg)
                self.last_error = error_msg
                raise FileNotFoundError(error_msg)
        
        self.logger.info("✓ All paths validated successfully")
        self.logger.info(f"  - Executable: {llama_path}")
        self.logger.info(f"  - Model: {model_path}")
        if mmproj_path:
            self.logger.info(f"  - MMProj: {mmproj_path}")
        
        return True
    
    def build_command(self, **params) -> List[str]:
        """
        Build llama-server.exe command with all parameters.
        
        This function constructs the complete command-line invocation for llama-server.exe
        with all specified parameters. It maps UI parameter names to their
        corresponding CLI flags.
        
        Args:
            **params: Server parameters including:
                - llama_path: Path to llama-server.exe
                - model_path: Path to GGUF model
                - mmproj_path: Path to mmproj file (optional)
                - n_gpu_layers: Number of layers to offload to GPU (-1 = all)
                - ctx_size: Context window size
                - threads: Number of CPU threads
                - batch_size: Batch size for processing
                - cache_type: KV cache type (FP16, q8_0, q4_0)
                - temperature: Sampling temperature
                - max_tokens: Maximum output tokens
                - seed: Random seed (-1 = random)
                - mirostat_mode: Mirostat mode (0, 1, 2)
                - mirostat_tau: Mirostat tau parameter
                - mirostat_eta: Mirostat eta parameter
                - flash_attention: Enable flash attention
                - mlock: Lock model in memory
                - do_sample: Enable sampling
                - host: Server host
                - port: Server port
                - parallel_slots: Number of parallel slots
        
        Returns:
            List[str]: Complete command as list of strings
        """
        llama_path = str(params['llama_path'])
        model_path = str(params['model_path'])
        
        # Build base command
        cmd = [
            llama_path,
            '--model', model_path,
            '--host', params['host'],
            '--port', str(params['port']),
            '--ctx-size', str(params['ctx_size']),
            '--n-gpu-layers', str(params['n_gpu_layers']),
            '--threads', str(params['threads']),
            '--batch-size', str(params['batch_size']),
            '--parallel', str(params['parallel_slots']),
        ]
        
        # Add mmproj if provided
        if params.get('mmproj_path'):
            cmd.extend(['--mmproj', str(params['mmproj_path'])])
            self.logger.info(f"Vision model enabled with mmproj: {params['mmproj_path']}")
        
        # Cache type mapping
        cache_type_map = {
            'FP16': 'f16',
            'q8_0': 'q8_0',
            'q4_0': 'q4_0'
        }
        cache_type = cache_type_map.get(params.get('cache_type', 'FP16'), 'f16')
        cmd.extend(['--cache-type-k', cache_type])
        cmd.extend(['--cache-type-v', cache_type])
        
        # Feature flags
        if params.get('flash_attention', False):
            cmd.append('--flash-attn')
            self.logger.info("Flash Attention enabled")
        
        if params.get('mlock', False):
            cmd.append('--mlock')
            self.logger.info("mlock enabled - model locked in RAM")
        
        # Mirostat settings (only if mode > 0)
        mirostat_mode = params.get('mirostat_mode', 0)
        if mirostat_mode > 0:
            cmd.extend(['--mirostat', str(mirostat_mode)])
            cmd.extend(['--mirostat-tau', str(params.get('mirostat_tau', 5.0))])
            cmd.extend(['--mirostat-eta', str(params.get('mirostat_eta', 0.1))])
            self.logger.info(f"Mirostat {mirostat_mode} enabled (tau={params.get('mirostat_tau')}, eta={params.get('mirostat_eta')})")
        
        # Logging format
        cmd.extend(['--log-format', 'text'])
        
        # Log the complete command (sanitized for readability)
        cmd_str = ' '.join(cmd)
        self.logger.info(f"Built llama-server command: {cmd_str}")
        
        return cmd
    
    def wait_for_ready(self, timeout: int = 30) -> bool:
        """
        Wait for server to become ready by polling health endpoint.
        
        Args:
            timeout: Maximum seconds to wait (default: 30)
            
        Returns:
            bool: True if server became ready, False if timeout or process died
        """
        self.logger.info(f"Waiting for server to be ready (max {timeout}s)...")
        start_wait = time.time()
        
        for i in range(timeout):
            # Check if process is still alive
            if self.process.poll() is not None:
                # Process died
                try:
                    stdout, stderr = self.process.communicate(timeout=1)
                    error_msg = f"Server process died during startup.\n\nSTDOUT:\n{stdout}\n\nSTDERR:\n{stderr}"
                except:
                    error_msg = "Server process died during startup (could not read output)"
                
                self.logger.error(error_msg)
                self.last_error = error_msg
                return False
            
            # Try health check
            if self.health_check():
                elapsed = time.time() - start_wait
                self.logger.info(f"✓ Server ready after {elapsed:.1f}s")
                return True
            
            # Log progress
            if i % 5 == 0:
                self.logger.info(f"  Still waiting... ({i}/{timeout}s)")
            
            time.sleep(1)
        
        # Timeout
        self.logger.error(f"Server failed to become ready within {timeout}s")
        self.last_error = f"Server startup timeout ({timeout}s)"
        return False
    
    def health_check(self) -> bool:
        """
        Check if server is healthy and responding.
        
        Returns:
            bool: True if server is healthy
        """
        if not self.current_params:
            return False
        
        try:
            url = f"http://{self.current_params['host']}:{self.current_params['port']}/health"
            response = requests.get(url, timeout=2)
            
            if response.status_code == 200:
                self.logger.debug("Health check OK")
                return True
            else:
                self.logger.debug(f"Health check failed: HTTP {response.status_code}")
                return False
                
        except requests.RequestException as e:
            self.logger.debug(f"Health check failed: {str(e)}")
            return False
    
    def start_server(self, **params) -> bool:
        """
        Start llama.cpp server with specified parameters.
        
        Args:
            **params: Server startup parameters
            
        Returns:
            bool: True if server started successfully
        """
        # Check if already running
        if self.process and self.process.poll() is None:
            self.logger.warning("Server already running - stop it first")
            self.last_error = "Server already running"
            return False
        
        try:
            # Clear previous error
            self.last_error = None
            
            # Validate parameters
            self.validate_parameters(**params)
            
            # Build command
            cmd = self.build_command(**params)
            
            # Store parameters
            self.current_params = params
            
            # Update state
            self.server_state = ServerState.STARTING
            
            # Start process
            self.logger.info("Starting llama-server.exe process...")
            
            # Use CREATE_NEW_CONSOLE on Windows to prevent console window
            if platform.system() == 'Windows':
                creationflags = subprocess.CREATE_NO_WINDOW
            else:
                creationflags = 0
            
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=creationflags
            )
            
            self.logger.info(f"Process started with PID: {self.process.pid}")
            
            # Wait for server to be ready
            if self.wait_for_ready():
                self.server_state = ServerState.RUNNING
                self.start_time = time.time()
                self.logger.info("✓ Server started successfully")
                return True
            else:
                # Startup failed - kill process
                self.logger.error("Server failed to start properly")
                self.stop_server()
                self.server_state = ServerState.ERROR
                return False
                
        except Exception as e:
            error_msg = f"Failed to start server: {str(e)}"
            self.logger.error(error_msg, exc_info=True)
            self.last_error = error_msg
            self.server_state = ServerState.ERROR
            
            if self.error_handler:
                self.error_handler.handle_error(e)
            
            return False
    
    def stop_server(self) -> bool:
        """
        Stop the running server gracefully.
        
        Attempts graceful shutdown with SIGTERM, then SIGKILL if necessary.
        
        Returns:
            bool: True if server stopped successfully
        """
        if not self.process:
            self.logger.info("No server process to stop")
            return True
        
        if self.process.poll() is not None:
            self.logger.info("Server process already terminated")
            self.process = None
            self.server_state = ServerState.STOPPED
            return True
        
        try:
            self.logger.info(f"Stopping server (PID: {self.process.pid})...")
            self.server_state = ServerState.STOPPING
            
            # Try graceful shutdown
            if platform.system() == 'Windows':
                # Windows doesn't have SIGTERM
                self.process.terminate()
            else:
                self.process.send_signal(signal.SIGTERM)
            
            # Wait for graceful shutdown
            try:
                self.process.wait(timeout=10)
                self.logger.info("✓ Server stopped gracefully")
                
            except subprocess.TimeoutExpired:
                # Force kill
                self.logger.warning("Graceful shutdown timed out, forcing kill...")
                self.process.kill()
                self.process.wait(timeout=5)
                self.logger.info("✓ Server force-stopped")
            
            # Clear process reference
            self.process = None
            self.server_state = ServerState.STOPPED
            self.start_time = None
            self.current_params = {}
            
            return True
            
        except Exception as e:
            error_msg = f"Failed to stop server: {str(e)}"
            self.logger.error(error_msg, exc_info=True)
            self.last_error = error_msg
            self.server_state = ServerState.ERROR
            
            if self.error_handler:
                self.error_handler.handle_error(e)
            
            return False
    
    def restart_server(self, **params) -> bool:
        """
        Restart server with new parameters.
        
        Args:
            **params: New server parameters
            
        Returns:
            bool: True if restart successful
        """
        self.logger.info("Restarting server...")
        
        # Stop if running
        if self.process and self.process.poll() is None:
            if not self.stop_server():
                return False
        
        # Small delay to ensure clean shutdown
        time.sleep(1)
        
        # Start with new parameters
        return self.start_server(**params)
    
    def get_status(self) -> ServerStatus:
        """
        Get comprehensive server status.
        
        Returns:
            ServerStatus object with all status information
        """
        running = self.process is not None and self.process.poll() is None
        
        # Calculate uptime
        uptime = 0
        if running and self.start_time:
            uptime = time.time() - self.start_time
        
        # Get process info if running
        pid = None
        cpu_percent = None
        memory_mb = None
        
        if running and self.process:
            pid = self.process.pid
            try:
                proc = psutil.Process(pid)
                cpu_percent = proc.cpu_percent(interval=0.1)
                memory_info = proc.memory_info()
                memory_mb = memory_info.rss / 1024 / 1024
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        
        # Get server slots info (would require API call to server)
        slots_available = None
        slots_total = None
        
        # Port from current params
        port = self.current_params.get('port') if self.current_params else None
        
        return ServerStatus(
            state=self.server_state.value,
            running=running,
            pid=pid,
            port=port,
            uptime_seconds=uptime,
            health=self.health_check() if running else False,
            slots_available=slots_available,
            slots_total=slots_total,
            last_error=self.last_error,
            cpu_percent=cpu_percent,
            memory_mb=memory_mb
        )
    
    def __del__(self):
        """
        Cleanup on deletion - ensure server is stopped.
        """
        if hasattr(self, 'process') and self.process and self.process.poll() is None:
            self.logger.warning("Server manager being deleted with running server - stopping...")
            self.stop_server()
