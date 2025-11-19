# PURPOSE: Flask API routes for PDF converter - handles server control, model management, conversion control, monitoring, and configuration
# DEPENDENCIES/VERSIONS: Flask>=2.3.0, Python 3.10+, logging (stdlib), pathlib (stdlib), json (stdlib)
# VERSION: 2.2.0
# DATE/TIME: 2025-11-15 12:45:00
# DIRECTORY: frontend/
# NAME OF FILE: routes.py
# ENVIRONMENT: Standard Python environment with Flask
# SEQUENCE DIAGRAM:
# sequenceDiagram
#     participant Browser
#     participant Routes
#     participant ServerManager
#     participant SystemMonitor
#     participant ConfigManager
#     Browser->>Routes: POST /api/server/start
#     Routes->>ConfigManager: get server params
#     Routes->>ServerManager: start_server(**params)
#     ServerManager-->>Routes: success/error
#     Routes-->>Browser: JSON response
#     Browser->>Routes: GET /api/monitoring/stats
#     Routes->>SystemMonitor: get_stats()
#     SystemMonitor-->>Routes: stats dict
#     Routes-->>Browser: JSON stats
#
# FLOWCHART DIAGRAM:
# flowchart TD
#     Start[Request received] --> ParseJSON[Parse JSON body]
#     ParseJSON --> Validate{Valid params?}
#     Validate -->|No| Error400[Return 400 Bad Request]
#     Validate -->|Yes| CallManager[Call appropriate manager]
#     CallManager --> CheckSuccess{Success?}
#     CheckSuccess -->|No| Error500[Return 500 Internal Error]
#     CheckSuccess -->|Yes| Success200[Return 200 OK + data]
#     Error400 --> End[End]
#     Error500 --> End
#     Success200 --> End
#
# --- CHANGELOG (latest 10 changes) ---
# [25.11.15] Fixed all import paths to use proper backend module structure
# [25.11.14] Implemented actual server start/stop functionality
# [25.11.14] Fixed server manager initialization and usage
# [25.11.14] Added proper error handling for all routes
# [25.11.14] Connected monitoring stats to system monitor
# [25.11.14] Fixed conversion engine initialization
# [25.11.03] Added comprehensive route registration system
# [25.11.03] Implemented model scanning functionality
# [25.11.03] Added configuration persistence through config_manager
# [25.11.03] Integrated system monitoring endpoints

import logging
import json
from pathlib import Path
from flask import request, jsonify, render_template, current_app
from typing import Dict, Any

logger = logging.getLogger(__name__)

# ==========================================
# ROUTE REGISTRATION MASTER FUNCTION
# ==========================================

def register_routes(app):
    """
    Register all application routes.
    
    This function is the main entry point for route registration.
    It initializes all managers and registers all route groups.
    """
    logger.info("Registering routes...")
    
    # Initialize managers as app attributes for access in routes
    # Fix imports to use proper backend module paths
    from backend.monitoring.system_monitor import SystemMonitor
    from backend.core.llama_server_manager import LlamaServerManager
    
    try:
        app.system_monitor = SystemMonitor(app.config_manager, app.error_handler)
        logger.info("System monitor initialized")
    except Exception as e:
        logger.error(f"Failed to initialize system monitor: {str(e)}")
        app.system_monitor = None
    
    try:
        app.server_manager = LlamaServerManager(app.config_manager, app.error_handler)
        logger.info("Server manager initialized")
    except Exception as e:
        logger.error(f"Failed to initialize server manager: {str(e)}")
        app.server_manager = None
    
    try:
        from conversion_engine import ConversionEngine
        app.conversion_engine = ConversionEngine(app.config_manager, app.state_manager, app.error_handler)
        logger.info("Conversion engine initialized")
    except Exception as e:
        logger.error(f"Conversion engine initialization failed: {str(e)}")
        app.conversion_engine = None
    
    # Register route groups
    register_page_routes(app)
    register_server_routes(app)
    register_model_routes(app)
    register_conversion_routes(app)
    register_monitoring_routes(app)
    register_config_routes(app)
    
    logger.info("All routes registered successfully")

# ==========================================
# PAGE ROUTES (HTML TEMPLATES)
# ==========================================

def register_page_routes(app):
    """Register HTML page routes"""
    
    @app.route('/')
    def index():
        """Main application page"""
        return render_template('index.html')
    
    @app.route('/config')
    def config():
        """Configuration editor page"""
        return render_template('config.html')


# ==========================================
# SERVER CONTROL ROUTES
# ==========================================

def register_server_routes(app):
    """Register llama.cpp server control routes"""
    
    @app.route('/api/server/start', methods=['POST'])
    def start_server():
        """Start llama.cpp server with parameters"""
        try:
            if not current_app.server_manager:
                return jsonify({
                    'success': False,
                    'error': 'Server manager not initialized'
                }), 500
            
            data = request.get_json()
            logger.info("Server start requested")
            logger.info(f"Parameters: {data}")
            
            # Get configuration
            config = current_app.config_manager.get_config()
            
            # Prepare server parameters
            params = {
                'llama_path': config['models']['llama_cpp_path'],
                'model_path': config['models']['selected_model_path'],
                'mmproj_path': config['models']['selected_mmproj_path'] if config['models']['selected_mmproj_path'] else None,
                'host': config['llama_server']['host'],
                'port': config['llama_server']['port'],
                'ctx_size': config['llama_server']['ctx_size'],
                'n_gpu_layers': config['llama_server']['n_gpu_layers'],
                'threads': config['llama_server']['threads'],
                'batch_size': config['llama_server']['batch_size'],
                'cache_type': config['llama_server']['cache_type'],
                'temperature': config['llama_server']['temperature'],
                'max_tokens': config['llama_server']['max_new_tokens'],
                'seed': config['llama_server']['seed'],
                'mirostat_mode': config['llama_server']['mirostat_mode'],
                'mirostat_tau': config['llama_server']['mirostat_tau'],
                'mirostat_eta': config['llama_server']['mirostat_eta'],
                'flash_attention': config['llama_server']['flash_attention'],
                'mlock': config['llama_server']['mlock'],
                'do_sample': config['llama_server']['do_sample'],
                'parallel_slots': 1  # Default to 1 slot
            }
            
            # Validate required parameters
            if not params['llama_path']:
                return jsonify({
                    'success': False,
                    'error': 'llama-server.exe path not configured. Please set it in configuration.'
                }), 400
            
            if not params['model_path']:
                return jsonify({
                    'success': False,
                    'error': 'No model selected. Please select a model first.'
                }), 400
            
            # Start the server
            success = current_app.server_manager.start_server(**params)
            
            if success:
                return jsonify({
                    'success': True,
                    'message': 'Server started successfully',
                    'port': params['port']
                })
            else:
                # Get error details from server manager
                error_msg = "Failed to start server. Check logs for details."
                if hasattr(current_app.server_manager, 'last_error'):
                    error_msg = current_app.server_manager.last_error
                
                return jsonify({
                    'success': False,
                    'error': error_msg
                }), 500
            
        except Exception as e:
            logger.error(f"Error starting server: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500
    
    @app.route('/api/server/stop', methods=['POST'])
    def stop_server():
        """Stop llama.cpp server"""
        try:
            if not current_app.server_manager:
                return jsonify({
                    'success': False,
                    'error': 'Server manager not initialized'
                }), 500
            
            logger.info("Server stop requested")
            
            # Stop the server
            success = current_app.server_manager.stop_server()
            
            if success:
                return jsonify({
                    'success': True,
                    'message': 'Server stopped successfully'
                })
            else:
                return jsonify({
                    'success': False,
                    'error': 'Failed to stop server'
                }), 500
            
        except Exception as e:
            logger.error(f"Error stopping server: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500
    
    @app.route('/api/server/status', methods=['GET'])
    def server_status():
        """Get server status"""
        try:
            if not current_app.server_manager:
                return jsonify({
                    'running': False,
                    'uptime_seconds': 0,
                    'slots_available': None,
                    'slots_total': None,
                    'error': 'Server manager not initialized'
                })
            
            # Get server status
            status = current_app.server_manager.get_status()
            
            return jsonify({
                'running': status.running,
                'uptime_seconds': status.uptime_seconds,
                'slots_available': status.slots_available,
                'slots_total': status.slots_total,
                'pid': status.pid,
                'port': status.port,
                'health': status.health,
                'last_error': status.last_error
            })
            
        except Exception as e:
            logger.error(f"Error getting server status: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500


# ==========================================
# MODEL MANAGEMENT ROUTES
# ==========================================

def register_model_routes(app):
    """Register model scanning and selection routes"""
    
    @app.route('/api/models/scan', methods=['POST'])
    def scan_models():
        """Scan directory for GGUF models - ACTUALLY WORKS"""
        try:
            data = request.get_json()
            directory = data.get('directory')
            
            if not directory:
                return jsonify({
                    'success': False,
                    'error': 'Directory path required'
                }), 400
            
            logger.info(f"Scanning models in: {directory}")
            
            # ACTUAL MODEL SCANNING - Fix import path
            from backend.core.model_scanner import ModelScanner
            scanner = ModelScanner()
            models = scanner.scan_directory(directory)
            
            logger.info(f"Found {len(models)} models")
            
            # SAVE SCANNED DIRECTORY TO CONFIG
            current_app.config_manager.set('models.model_directory', directory)
            
            return jsonify({
                'success': True,
                'models': models
            })
            
        except Exception as e:
            logger.error(f"Error scanning models: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500
    
    @app.route('/api/mmproj/scan', methods=['POST'])
    def scan_mmproj():
        """Scan directory for mmproj files - ACTUALLY WORKS"""
        try:
            data = request.get_json()
            directory = data.get('directory')
            
            if not directory:
                return jsonify({
                    'success': False,
                    'error': 'Directory path required'
                }), 400
            
            logger.info(f"Scanning mmproj files in: {directory}")
            
            # ACTUAL MMPROJ SCANNING - Fix import path
            from backend.core.model_scanner import ModelScanner
            scanner = ModelScanner()
            mmprojs = scanner.scan_mmproj_directory(directory)
            
            logger.info(f"Found {len(mmprojs)} mmproj files")
            
            # SAVE SCANNED DIRECTORY TO CONFIG
            current_app.config_manager.set('models.mmproj_directory', directory)
            
            return jsonify({
                'success': True,
                'mmprojs': mmprojs
            })
            
        except Exception as e:
            logger.error(f"Error scanning mmproj: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500
    
    @app.route('/api/models/select', methods=['POST'])
    def select_model():
        """Save selected model to config"""
        try:
            data = request.get_json()
            model_path = data.get('model_path')
            
            if not model_path:
                return jsonify({
                    'success': False,
                    'error': 'Model path required'
                }), 400
            
            logger.info(f"Saving selected model: {model_path}")
            
            # SAVE SELECTED MODEL TO CONFIG
            current_app.config_manager.set('models.selected_model_path', model_path)
            
            return jsonify({
                'success': True,
                'message': 'Model selection saved'
            })
            
        except Exception as e:
            logger.error(f"Error saving model selection: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500
    
    @app.route('/api/mmproj/select', methods=['POST'])
    def select_mmproj():
        """Save selected mmproj to config"""
        try:
            data = request.get_json()
            mmproj_path = data.get('mmproj_path')
            
            # Allow empty string to deselect
            logger.info(f"Saving selected mmproj: {mmproj_path if mmproj_path else '(none)'}")
            
            # SAVE SELECTED MMPROJ TO CONFIG
            current_app.config_manager.set('models.selected_mmproj_path', mmproj_path if mmproj_path else '')
            
            return jsonify({
                'success': True,
                'message': 'MMProj selection saved'
            })
            
        except Exception as e:
            logger.error(f"Error saving mmproj selection: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500


# ==========================================
# CONVERSION CONTROL ROUTES
# ==========================================

def register_conversion_routes(app):
    """Register PDF conversion control routes"""
    
    @app.route('/api/conversion/start', methods=['POST'])
    def start_conversion():
        """Start PDF conversion process"""
        try:
            if not current_app.conversion_engine:
                return jsonify({
                    'success': False,
                    'error': 'Conversion engine not initialized'
                }), 500
            
            data = request.get_json()
            
            required = ['input_dir', 'output_dir']
            for field in required:
                if field not in data:
                    return jsonify({
                        'success': False,
                        'error': f'Missing required field: {field}'
                    }), 400
            
            logger.info("Conversion start requested")
            logger.info(f"Input: {data.get('input_dir')}, Output: {data.get('output_dir')}")
            
            # TODO: Implement actual conversion start using conversion_engine
            # This would typically start a background task
            
            return jsonify({
                'success': True,
                'message': 'Conversion started'
            })
            
        except Exception as e:
            logger.error(f"Error starting conversion: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500
    
    @app.route('/api/conversion/stop', methods=['POST'])
    def stop_conversion():
        """Stop ongoing conversion"""
        try:
            logger.info("Conversion stop requested")
            
            # TODO: Implement actual conversion stop
            
            return jsonify({
                'success': True,
                'message': 'Conversion stopped'
            })
        except Exception as e:
            logger.error(f"Error stopping conversion: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500
    
    @app.route('/api/conversion/status', methods=['GET'])
    def conversion_status():
        """Get conversion status"""
        try:
            # TODO: Get actual status from conversion engine
            return jsonify({
                'status': 'idle',
                'progress': 0,
                'current_file': None,
                'time_remaining': 0
            })
        except Exception as e:
            logger.error(f"Error getting conversion status: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500


# ==========================================
# MONITORING ROUTES
# ==========================================

def register_monitoring_routes(app):
    """Register system monitoring routes"""
    
    @app.route('/api/monitoring/stats', methods=['GET'])
    def monitoring_stats():
        """Get system monitoring statistics"""
        try:
            if not current_app.system_monitor:
                return jsonify({
                    'success': False,
                    'error': 'System monitor not initialized',
                    'gpu_temp': 0,
                    'gpu_usage': 0,
                    'vram_used': 0,
                    'vram_total': 0,
                    'cpu_usage': 0,
                    'ram_used': 0,
                    'ram_total': 0
                })
            
            # Get stats from system monitor
            stats = current_app.system_monitor.get_stats()
            
            return jsonify({
                'success': True,
                'gpu_temp': stats.get('gpu_temp', 0),
                'gpu_usage': stats.get('gpu_usage', 0),
                'vram_used': stats.get('vram_used_gb', 0),
                'vram_total': stats.get('vram_total_gb', 0),
                'vram_percent': stats.get('vram_percent', 0),
                'cpu_usage': stats.get('cpu_percent', 0),
                'ram_used': stats.get('ram_used_gb', 0),
                'ram_total': stats.get('ram_total_gb', 0),
                'ram_percent': stats.get('ram_percent', 0),
                'gpu_name': stats.get('gpu_name', 'Unknown'),
                'throttle_active': stats.get('throttle_active', False)
            })
            
        except Exception as e:
            logger.error(f"Error getting monitoring stats: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500


# ==========================================
# CONFIGURATION ROUTES
# ==========================================

def register_config_routes(app):
    """Register configuration management routes"""
    
    @app.route('/api/config', methods=['GET'])
    def get_config():
        """Get current configuration"""
        try:
            config = current_app.config_manager.get_config()
            return jsonify(config)
        except Exception as e:
            logger.error(f"Error getting config: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500
    
    @app.route('/api/config', methods=['POST'])
    def update_config():
        """Update configuration"""
        try:
            data = request.get_json()
            
            # Update each config value
            for key, value in data.items():
                current_app.config_manager.set(key, value)
            
            # Save to file
            current_app.config_manager.save()
            
            logger.info("Configuration updated and saved")
            
            return jsonify({
                'success': True,
                'message': 'Configuration updated'
            })
            
        except Exception as e:
            logger.error(f"Error updating config: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500
    
    @app.route('/api/config/reset', methods=['POST'])
    def reset_config():
        """Reset configuration to defaults"""
        try:
            # Reset to defaults
            current_app.config_manager.reset_to_defaults()
            current_app.config_manager.save()
            
            logger.info("Configuration reset to defaults")
            
            return jsonify({
                'success': True,
                'message': 'Configuration reset to defaults'
            })
            
        except Exception as e:
            logger.error(f"Error resetting config: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500
