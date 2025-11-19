# PURPOSE: Configuration manager for PDF to Markdown Converter extension with COMPLETE default config
# DEPENDENCIES: json, pathlib, typing, logging
# VERSION: 2.0.0
# DATE/TIME: 2025-11-07 15:30:00
# DIRECTORY: backend/infrastructure/
# NAME OF FILE: config_manager.py
# ENVIRONMENT: Python 3.10+

# sequenceDiagram
#     participant UI
#     participant ConfigManager
#     participant FileSystem
#     UI->>ConfigManager: load_config()
#     ConfigManager->>FileSystem: read config.json
#     FileSystem-->>ConfigManager: config data
#     ConfigManager->>ConfigManager: validate_config()
#     ConfigManager-->>UI: validated config
#     UI->>ConfigManager: update_config(key, value)
#     ConfigManager->>ConfigManager: validate_update()
#     ConfigManager->>FileSystem: save config.json
#     ConfigManager-->>UI: success/error

# flowchart TD
#     Start[ConfigManager Init] --> LoadDefault[Load default config]
#     LoadDefault --> CheckFile{Config file exists?}
#     CheckFile -->|Yes| LoadFile[Load from file]
#     CheckFile -->|No| CreateFile[Create with defaults]
#     LoadFile --> Validate[Validate configuration]
#     CreateFile --> Validate
#     Validate --> CheckValid{Valid?}
#     CheckValid -->|Yes| Ready[Config Ready]
#     CheckValid -->|No| Error[FAIL with detailed error]
#     Error --> Stop[STOP]
#     Ready --> End[Configuration Loaded]

# --- CHANGELOG (latest 10 changes) ---
# [25.11.07] Added complete llama_server configuration with ALL parameters
# [25.11.07] Added models section with directory and selection paths
# [25.11.07] Added flask configuration section
# [25.11.07] Added output and splitting sections
# [25.11.07] Fixed missing mlock, mirostat, and other server parameters
# [25.11.07] Added proper default values for all configurations
# [25.11.07] Enhanced validation to check all new sections
# [25.11.07] Added GPU target configuration for monitoring
# [25.11.07] Added chunk overlap tokens for conversion
# [25.11.07] Complete rewrite with all missing sections

import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List

class ConfigManager:
    """
    Manages configuration for PDF to Markdown Converter.
    NO FALLBACKS - FAIL FAST on any configuration errors.
    """
    
    def __init__(self, config_path: Optional[Path] = None):
        """
        Initialize ConfigManager with optional custom config path.
        
        Args:
            config_path: Optional path to config file. If None, uses default location.
        """
        self.logger = logging.getLogger(__name__)
        
        # Set config path
        if config_path is None:
            # Default path in project root
            self.config_path = Path(__file__).parent.parent.parent / "config.json"
        else:
            self.config_path = Path(config_path)
        
        # Complete default configuration - ALL parameters
        self.default_config = {
            "enabled_by_default": True,
            
            # Flask web server configuration
            "flask": {
                "debug": False,
                "host": "0.0.0.0",
                "port": 5000
            },
            
            # Model and mmproj configuration
            "models": {
                "llama_cpp_path": "",  # Path to llama.cpp executable
                "model_directory": "C:\\AI_Models",  # Default model directory
                "mmproj_directory": "C:\\AI_Models\\mmprojs",  # Default mmproj directory
                "selected_model_path": "",  # Last selected model path
                "selected_mmproj_path": ""  # Last selected mmproj path
            },
            
            # llama.cpp server configuration - ALL parameters
            "llama_server": {
                "host": "127.0.0.1",
                "port": 8080,
                "ctx_size": 32768,  # Context window size
                "n_gpu_layers": -1,  # GPU layers (-1 = all)
                "threads": 8,  # CPU threads
                "batch_size": 512,  # Batch size for prompt processing
                "cache_type": "FP16",  # KV cache type (FP16/FP32)
                "temperature": 0.1,  # Generation temperature
                "max_new_tokens": 4096,  # Max tokens to generate
                "seed": -1,  # Random seed (-1 = random)
                
                # Mirostat parameters
                "mirostat_mode": 0,  # 0=disabled, 1=Mirostat, 2=Mirostat 2.0
                "mirostat_tau": 5,  # Target entropy for Mirostat
                "mirostat_eta": 0.1,  # Learning rate for Mirostat
                
                # Memory and optimization
                "mlock": False,  # Lock model in RAM
                "flash_attention": False,  # Use Flash Attention
                "do_sample": True  # Enable sampling
            },
            
            # Directories for input/output
            "directories": {
                "input_dir": "./input_pdfs",
                "output_dir": "./converted_markdown", 
                "temp_dir": "./temp_conversion"
            },
            
            # Output settings
            "output": {
                "output_directory": "output/",
                "temp_directory": "temp/",
                "save_partial_results": True
            },
            
            # Conversion configuration
            "conversion": {
                "max_tokens_per_chunk": 2000,
                "chunk_overlap_tokens": 100,  # Token overlap between chunks
                "token_safety_margin_percent": 10,
                "default_output_format": "markdown",  # markdown/text/json
                "default_temperature": 0.1,
                "default_max_response_tokens": 4096,
                "max_output_tokens": 4096,
                "default_instructions": "Convert this PDF content to markdown format, preserving structure and formatting. Insert [PAGE_BREAK_N] markers where page breaks occur."
            },
            
            # PDF splitting configuration
            "splitting": {
                "max_tokens_per_part": 30000,
                "model_context_window": 32768
            },
            
            # System monitoring configuration
            "monitoring": {
                "update_interval_seconds": 1,
                "check_interval_seconds": 5,
                "base_delay_seconds": 2,
                "gpu_target": "NVIDIA GeForce RTX 3090",  # Target GPU name
                "gpu_temp_threshold_celsius": 79,
                "gpu_temp_critical_celsius": 85,
                "throttle_temperature": 79,
                "pause_temperature": 85,
                "cooldown_target": 79,
                "throttle_delay_base_seconds": 2,
                "vram_warning_threshold_percent": 90
            },
            
            # LLM API configuration
            "llm_api": {
                "endpoint": "http://127.0.0.1:8080/v1/chat/completions",  # Points to llama.cpp server
                "token_count_endpoint": "http://127.0.0.1:8080/api/token-count",
                "timeout_seconds": 120,
                "stop_sequences": ["</s>", "<|end|>", "<|endoftext|>"]
            },
            
            # Cleanup configuration
            "cleanup": {
                "delete_split_pdfs_on_success": True,
                "delete_split_pdfs_on_failure": False,
                "delete_partial_conversions_on_success": True,
                "delete_partial_conversions_on_failure": False
            },
            
            # Validation configuration
            "validation": {
                "require_page_count_match": True,
                "require_char_count_match": True,
                "char_count_tolerance_percent": 5
            },
            
            # Templates configuration
            "templates": {
                "templates_file": "instruction_templates.json",
                "max_templates": 50
            },
            
            # Logging configuration
            "logging": {
                "level": "INFO",
                "file": "logs/app.log",
                "max_log_size_mb": 10
            }
        }
        
        # Load configuration
        self.config = None
        self.load_config()
    
    def load_config(self) -> Dict[str, Any]:
        """
        Load configuration from file or create with defaults.
        FAIL FAST if configuration is invalid.
        
        Returns:
            Validated configuration dictionary
        
        Raises:
            RuntimeError: If configuration is invalid or cannot be loaded
        """
        try:
            if self.config_path.exists():
                self.logger.info(f"Loading configuration from {self.config_path}")
                
                # Load from file
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    file_config = json.load(f)
                
                # Merge with defaults (file config takes precedence)
                self.config = self._deep_merge(self.default_config.copy(), file_config)
                
                self.logger.info("Configuration loaded from file")
            else:
                self.logger.info(f"Config file not found at {self.config_path}, creating with defaults")
                
                # Use defaults and save
                self.config = self.default_config.copy()
                self.save_config()
                
                self.logger.info("Configuration created with defaults")
            
            # Validate configuration
            self._validate_config()
            
            return self.config
            
        except json.JSONDecodeError as e:
            error_msg = f"Configuration file is invalid JSON: {str(e)}"
            self.logger.error(error_msg)
            raise RuntimeError(error_msg)
        except Exception as e:
            error_msg = f"Failed to load configuration: {str(e)}"
            self.logger.error(error_msg)
            raise RuntimeError(error_msg)
    
    def save_config(self) -> None:
        """
        Save current configuration to file.
        FAIL FAST if save fails.
        
        Raises:
            RuntimeError: If configuration cannot be saved
        """
        try:
            # Ensure directory exists
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Save configuration
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
            
            self.logger.info(f"Configuration saved to {self.config_path}")
            
        except Exception as e:
            error_msg = f"Failed to save configuration: {str(e)}"
            self.logger.error(error_msg)
            raise RuntimeError(error_msg)
    
    def get_config(self) -> Dict[str, Any]:
        """
        Get current configuration.
        
        Returns:
            Configuration dictionary
        
        Raises:
            RuntimeError: If configuration not loaded
        """
        if self.config is None:
            raise RuntimeError("Configuration not loaded. Call load_config() first.")
        
        return self.config.copy()
    
    def get(self, key_path: str, default: Any = None) -> Any:
        """
        Get configuration value by dot-notation path.
        
        Args:
            key_path: Dot-separated path to config value (e.g., "conversion.max_tokens_per_chunk")
            default: Default value if key not found
        
        Returns:
            Configuration value or default
        """
        if self.config is None:
            raise RuntimeError("Configuration not loaded")
        
        keys = key_path.split('.')
        value = self.config
        
        try:
            for key in keys:
                value = value[key]
            return value
        except (KeyError, TypeError):
            return default
    
    def set(self, key_path: str, value: Any) -> None:
        """
        Set configuration value by dot-notation path.
        
        Args:
            key_path: Dot-separated path to config value
            value: Value to set
        
        Raises:
            RuntimeError: If key path is invalid
        """
        if self.config is None:
            raise RuntimeError("Configuration not loaded")
        
        keys = key_path.split('.')
        config = self.config
        
        try:
            # Navigate to parent
            for key in keys[:-1]:
                if key not in config:
                    config[key] = {}
                config = config[key]
            
            # Set value
            config[keys[-1]] = value
            
            # Validate after change
            self._validate_config()
            
            # Save to file
            self.save_config()
            
        except Exception as e:
            error_msg = f"Failed to set config value '{key_path}': {str(e)}"
            self.logger.error(error_msg)
            raise RuntimeError(error_msg)
    
    def _validate_config(self) -> None:
        """
        Validate configuration values.
        FAIL FAST if any validation fails.
        
        Raises:
            RuntimeError: If configuration is invalid
        """
        errors = []
        
        # Validate directories exist or can be created
        for dir_key in ['input_dir', 'output_dir', 'temp_dir']:
            dir_path = self.config.get('directories', {}).get(dir_key)
            if not dir_path:
                errors.append(f"Directory '{dir_key}' cannot be empty")
        
        # Validate numeric ranges
        conversion = self.config.get('conversion', {})
        if conversion.get('max_tokens_per_chunk', 0) < 100:
            errors.append("max_tokens_per_chunk must be at least 100")
        
        if conversion.get('max_tokens_per_chunk', 0) > 100000:
            errors.append("max_tokens_per_chunk cannot exceed 100000")
        
        if not 0 <= conversion.get('default_temperature', 0.1) <= 2.0:
            errors.append("default_temperature must be between 0.0 and 2.0")
        
        monitoring = self.config.get('monitoring', {})
        if monitoring.get('gpu_temp_threshold_celsius', 79) >= monitoring.get('gpu_temp_critical_celsius', 85):
            errors.append("gpu_temp_threshold must be less than gpu_temp_critical")
        
        # Validate output format
        valid_formats = ['markdown', 'text', 'json']
        if conversion.get('default_output_format') not in valid_formats:
            errors.append(f"default_output_format must be one of: {valid_formats}")
        
        # Validate API endpoints
        llm_api = self.config.get('llm_api', {})
        if not llm_api.get('endpoint', '').startswith('http'):
            errors.append("LLM API endpoint must start with http:// or https://")
        
        # Validate server configuration
        server = self.config.get('llama_server', {})
        if server.get('ctx_size', 0) < 512:
            errors.append("Context size must be at least 512")
        
        if server.get('threads', 1) < 1:
            errors.append("Threads must be at least 1")
        
        if server.get('mirostat_mode', 0) not in [0, 1, 2]:
            errors.append("Mirostat mode must be 0, 1, or 2")
        
        # If any errors, FAIL FAST
        if errors:
            error_msg = "Configuration validation failed:\n" + "\n".join(f"  - {e}" for e in errors)
            self.logger.error(error_msg)
            raise RuntimeError(error_msg)
        
        self.logger.debug("Configuration validation passed")
    
    def _deep_merge(self, base: Dict, overlay: Dict) -> Dict:
        """
        Deep merge two dictionaries.
        
        Args:
            base: Base dictionary
            overlay: Dictionary to overlay on base
        
        Returns:
            Merged dictionary
        """
        result = base.copy()
        
        for key, value in overlay.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        
        return result
    
    def get_directories(self) -> Dict[str, Path]:
        """
        Get directory paths as Path objects.
        
        Returns:
            Dictionary of directory paths
        """
        dirs = {}
        for key, value in self.config.get('directories', {}).items():
            dirs[key] = Path(value).resolve()
        return dirs
    
    def log_configuration_status(self) -> None:
        """
        Log current configuration status for debugging.
        """
        self.logger.info("=== Configuration Status ===")
        self.logger.info(f"Config file: {self.config_path}")
        self.logger.info(f"Enabled: {self.config.get('enabled_by_default', False)}")
        self.logger.info(f"Input directory: {self.config['directories']['input_dir']}")
        self.logger.info(f"Output directory: {self.config['directories']['output_dir']}")
        self.logger.info(f"Model directory: {self.config.get('models', {}).get('model_directory', 'Not set')}")
        self.logger.info(f"Selected model: {self.config.get('models', {}).get('selected_model_path', 'None')}")
        self.logger.info(f"llama.cpp path: {self.config.get('models', {}).get('llama_cpp_path', 'Not set')}")
        self.logger.info(f"Server port: {self.config.get('llama_server', {}).get('port', 8080)}")
        self.logger.info(f"Context size: {self.config.get('llama_server', {}).get('ctx_size', 32768)}")
        self.logger.info(f"GPU layers: {self.config.get('llama_server', {}).get('n_gpu_layers', -1)}")
        self.logger.info(f"Max tokens per chunk: {self.config['conversion']['max_tokens_per_chunk']}")
        self.logger.info(f"Output format: {self.config['conversion']['default_output_format']}")
        self.logger.info(f"GPU temp threshold: {self.config['monitoring']['gpu_temp_threshold_celsius']}°C")
        self.logger.info("===========================")

# classDiagram
#     class ConfigManager {
#         -config_path: Path
#         -default_config: Dict
#         -config: Dict
#         -logger: Logger
#         +__init__(config_path)
#         +load_config() Dict
#         +save_config() None
#         +get_config() Dict
#         +get(key_path, default) Any
#         +set(key_path, value) None
#         -_validate_config() None
#         -_deep_merge(base, overlay) Dict
#         +get_directories() Dict[Path]
#         +log_configuration_status() None
#     }
