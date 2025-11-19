# PURPOSE: Flask application entry point for PDF to Markdown Converter with llama.cpp integration
# DEPENDENCIES/VERSIONS: Flask==3.0.0, Python 3.10+, backend modules
# VERSION: 1.4.0
# DATE/TIME: 2025-11-07 16:45:00
# DIRECTORY: root/
# NAME OF FILE: app.py
# ENVIRONMENT: Standard Python environment with Flask

# sequenceDiagram
#     participant User
#     participant app.py
#     participant ConfigManager
#     participant StateManager
#     participant Flask
#     participant Routes
#     User->>app.py: python app.py
#     app.py->>app.py: setup_logging()
#     app.py->>app.py: create_app()
#     app.py->>ConfigManager: __init__()
#     ConfigManager-->>app.py: config loaded
#     app.py->>StateManager: __init__()
#     StateManager-->>app.py: state initialized
#     app.py->>Flask: __init__(app)
#     Flask-->>app.py: app created
#     app.py->>Routes: register_routes(app)
#     Routes-->>app.py: routes registered
#     app.py-->>User: Server running on http://localhost:5000

# flowchart TD
#     Start[python app.py] --> SetupLog[setup_logging]
#     SetupLog --> CreateApp[create_app]
#     CreateApp --> InitConfig[Initialize ConfigManager]
#     InitConfig --> CheckConfig{Config Valid?}
#     CheckConfig -->|No| ErrorConfig[Log Error & Exit]
#     CheckConfig -->|Yes| InitState[Initialize StateManager]
#     InitState --> CreateFlask[Create Flask App]
#     CreateFlask --> RegisterRoutes[Register API Routes]
#     RegisterRoutes --> SetupCORS[Setup CORS]
#     SetupCORS --> ErrorHandlers[Register Error Handlers]
#     ErrorHandlers --> CheckDebug{Debug Mode?}
#     CheckDebug -->|Yes| RunDebug[Run Debug Server]
#     CheckDebug -->|No| RunProd[Run Production Server]
#     RunDebug --> ServerRunning[Server Running]
#     RunProd --> ServerRunning
#     ServerRunning --> End[Ready for Requests]
#     ErrorConfig --> End

# --- CHANGELOG (latest 10 changes) ---
# [25.11.07] Fixed paths for exact directory structure
# [25.11.07] Template folder: frontend/templates
# [25.11.07] Static folder: frontend/static
# [25.11.07] Using backend/frontend subdirectory structure
# [25.11.06] Fixed Windows console UTF-8 encoding for emoji support
# [25.11.03] Created Flask entry point for llama.cpp integration
# [25.11.03] Integrated ConfigManager and StateManager
# [25.11.03] Added comprehensive error handling and logging
# [25.11.03] Implemented route registration from frontend.routes
# [25.11.03] Added CORS support for API access

import os
import sys
import logging
from pathlib import Path
from typing import Optional
import signal

from flask import Flask, jsonify
from flask_cors import CORS

# Add project root to path for imports
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# Import backend modules from proper subdirectories
from backend.infrastructure.config_manager import ConfigManager
from backend.infrastructure.state_manager import StateManager
from backend.infrastructure.error_handler import ErrorHandler

# Import frontend routes
from frontend.routes import register_routes


# ==========================================
# LOGGING SETUP
# ==========================================

def setup_logging() -> logging.Logger:
    """
    Configure application logging with Windows console encoding fix.
    Returns configured logger instance.
    """
    # Create logs directory if it doesn't exist
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    # Set console encoding to UTF-8 for Windows
    if sys.platform == 'win32':
        try:
            # Try to reconfigure stdout/stderr to UTF-8
            sys.stdout.reconfigure(encoding='utf-8')
            sys.stderr.reconfigure(encoding='utf-8')
        except Exception:
            # If reconfigure fails, continue without it
            pass
    
    # Configure root logger with UTF-8 encoding
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_dir / 'app.log', encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    
    return logging.getLogger(__name__)


# Initialize logger
logger = setup_logging()


# ==========================================
# GLOBAL STATE
# ==========================================

# Global instances (initialized in create_app)
config_manager: Optional[ConfigManager] = None
state_manager: Optional[StateManager] = None
error_handler: Optional[ErrorHandler] = None


# ==========================================
# FLASK APP FACTORY
# ==========================================

def create_app() -> Flask:
    """
    Create and configure Flask application.
    
    Returns:
        Configured Flask application instance
        
    Raises:
        RuntimeError: If configuration or initialization fails
    """
    global config_manager, state_manager, error_handler
    
    logger.info("=" * 80)
    logger.info("PDF TO MARKDOWN CONVERTER - STARTING")
    logger.info("=" * 80)
    
    try:
        # Create Flask app with exact paths for the directory structure
        app = Flask(__name__,
                   template_folder='frontend/templates',  # Templates in frontend/templates/
                   static_folder='frontend/static',      # Static files in frontend/static/
                   static_url_path='/static')            # URL path for static files
        
        logger.info("Flask app created")
        logger.info(f"Template folder: {app.template_folder}")
        logger.info(f"Static folder: {app.static_folder}")
        
        # Initialize configuration manager
        logger.info("Initializing configuration manager...")
        config_manager = ConfigManager()
        config = config_manager.get_config()
        logger.info("Configuration loaded successfully")
        
        # Set Flask secret key
        app.secret_key = os.environ.get('FLASK_SECRET_KEY', os.urandom(24).hex())
        
        # Initialize state manager
        logger.info("Initializing state manager...")
        state_manager = StateManager()
        logger.info("State manager initialized")
        
        # Initialize error handler
        logger.info("Initializing error handler...")
        error_handler = ErrorHandler()
        logger.info("Error handler initialized")
        
        # Store global objects in app context
        app.config_manager = config_manager
        app.state_manager = state_manager
        app.error_handler = error_handler
        
        # Register routes
        logger.info("Registering API routes...")
        register_routes(app)
        logger.info("Routes registered successfully")
        
        # Setup CORS
        logger.info("Setting up CORS...")
        CORS(app, resources={r"/api/*": {"origins": "*"}})
        logger.info("CORS configured")
        
        # Register error handlers
        register_error_handlers(app)
        
        # Log startup info
        logger.info("=" * 80)
        logger.info("APPLICATION INITIALIZED SUCCESSFULLY")
        logger.info("=" * 80)
        logger.info(f"Flask Debug Mode: {config.get('flask', {}).get('debug', False)}")
        logger.info(f"Server Host: {config.get('flask', {}).get('host', '0.0.0.0')}")
        logger.info(f"Server Port: {config.get('flask', {}).get('port', 5000)}")
        logger.info(f"llama.cpp Server Port: {config.get('llama_server', {}).get('port', 8080)}")
        logger.info("=" * 80)
        
        return app
        
    except Exception as e:
        logger.error("=" * 80)
        logger.error("APPLICATION INITIALIZATION FAILED")
        logger.error("=" * 80)
        logger.error(f"Error: {str(e)}", exc_info=True)
        logger.error("=" * 80)
        raise


# ==========================================
# ERROR HANDLERS
# ==========================================

def register_error_handlers(app: Flask):
    """Register Flask error handlers"""
    
    @app.errorhandler(404)
    def not_found(error):
        return jsonify({
            "error": "Not Found",
            "message": "The requested resource was not found",
            "status": 404
        }), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        logger.error(f"Internal server error: {str(error)}", exc_info=True)
        return jsonify({
            "error": "Internal Server Error",
            "message": "An internal error occurred",
            "status": 500
        }), 500
    
    @app.errorhandler(Exception)
    def handle_exception(error):
        logger.error(f"Unhandled exception: {str(error)}", exc_info=True)
        return jsonify({
            "error": "Internal Server Error",
            "message": str(error),
            "status": 500
        }), 500


# ==========================================
# SHUTDOWN HANDLERS
# ==========================================

def cleanup_on_shutdown():
    """Cleanup resources on application shutdown"""
    global state_manager
    
    logger.info("=" * 80)
    logger.info("SHUTTING DOWN APPLICATION")
    logger.info("=" * 80)
    
    try:
        if state_manager:
            # Stop any running conversions
            if state_manager.get_state('conversion_status') == 'running':
                logger.info("Stopping running conversion...")
                state_manager.update_state('conversion_status', 'stopped')
            
            # Stop llama.cpp server if running
            if state_manager.get_state('server_running'):
                logger.info("Stopping llama.cpp server...")
                # Note: Server manager will be called from routes
                state_manager.update_state('server_running', False)
        
        logger.info("Cleanup completed successfully")
        
    except Exception as e:
        logger.error(f"Error during cleanup: {str(e)}", exc_info=True)
    
    logger.info("=" * 80)
    logger.info("SHUTDOWN COMPLETE")
    logger.info("=" * 80)


def signal_handler(signum, frame):
    """Handle shutdown signals"""
    logger.info(f"Received signal {signum}")
    cleanup_on_shutdown()
    sys.exit(0)


# Register signal handlers
signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)


# ==========================================
# MAIN ENTRY POINT
# ==========================================

if __name__ == '__main__':
    try:
        # Create Flask application
        app = create_app()
        
        # Get configuration
        config = config_manager.get_config()
        flask_config = config.get('flask', {})
        
        host = flask_config.get('host', '0.0.0.0')
        port = flask_config.get('port', 5000)
        debug = flask_config.get('debug', False)
        
        # Run Flask server
        logger.info("Starting Flask server...")
        logger.info(f"Server will be available at: http://{host}:{port}")
        
        app.run(
            host=host,
            port=port,
            debug=debug,
            use_reloader=False  # Disable reloader to prevent double initialization
        )
        
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt")
        cleanup_on_shutdown()
        
    except Exception as e:
        logger.error("=" * 80)
        logger.error("FATAL ERROR")
        logger.error("=" * 80)
        logger.error(f"Error: {str(e)}", exc_info=True)
        logger.error("=" * 80)
        cleanup_on_shutdown()
        sys.exit(1)
