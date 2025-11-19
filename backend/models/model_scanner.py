# PURPOSE: Scan directories for GGUF model files and mmproj vision projector files - provides file discovery, metadata extraction, and file validation for llama.cpp models
# DEPENDENCIES/VERSIONS: Python 3.10+, pathlib (stdlib), struct (stdlib)
# VERSION: 1.0.0  
# DATE/TIME: 2025-11-06 09:30:00
# DIRECTORY: backend/models/
# NAME OF FILE: model_scanner.py
# ENVIRONMENT: Standard Python environment

import os
import logging
from pathlib import Path
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


class ModelScanner:
    """
    Scans directories for GGUF model files and mmproj files.
    Extracts basic metadata like file size and quantization type.
    """
    
    def __init__(self):
        """Initialize ModelScanner"""
        self.logger = logging.getLogger(__name__)
    
    def scan_models(self, directory: str) -> List[Dict]:
        """
        Scan directory for GGUF model files.
        
        Args:
            directory: Path to directory to scan
            
        Returns:
            List of dictionaries containing model information
        """
        models = []
        
        try:
            directory_path = Path(directory)
            
            if not directory_path.exists():
                self.logger.warning(f"Directory does not exist: {directory}")
                return models
            
            if not directory_path.is_dir():
                self.logger.warning(f"Path is not a directory: {directory}")
                return models
            
            self.logger.info(f"Scanning directory for GGUF models: {directory}")
            
            # Search for .gguf files recursively
            gguf_files = list(directory_path.rglob("*.gguf"))
            
            self.logger.info(f"Found {len(gguf_files)} GGUF files")
            
            for file_path in gguf_files:
                try:
                    model_info = self._extract_model_info(file_path)
                    if model_info:
                        models.append(model_info)
                        self.logger.debug(f"Added model: {model_info['name']}")
                        
                except Exception as e:
                    self.logger.error(f"Error processing {file_path}: {str(e)}")
                    continue
            
            # Sort by name
            models.sort(key=lambda x: x['name'].lower())
            
            self.logger.info(f"Successfully scanned {len(models)} GGUF models")
            
        except Exception as e:
            self.logger.error(f"Error scanning directory: {str(e)}", exc_info=True)
        
        return models
    
    def scan_mmproj(self, directory: str) -> List[Dict]:
        """
        Scan directory for mmproj (vision projector) files.
        
        Args:
            directory: Path to directory to scan
            
        Returns:
            List of dictionaries containing mmproj file information
        """
        mmprojs = []
        
        try:
            directory_path = Path(directory)
            
            if not directory_path.exists():
                self.logger.warning(f"Directory does not exist: {directory}")
                return mmprojs
            
            if not directory_path.is_dir():
                self.logger.warning(f"Path is not a directory: {directory}")
                return mmprojs
            
            self.logger.info(f"Scanning directory for mmproj files: {directory}")
            
            # Search for mmproj files - they're usually GGUF files with "mmproj" in name
            gguf_files = list(directory_path.rglob("*.gguf"))
            
            for file_path in gguf_files:
                try:
                    # Check if filename contains "mmproj"
                    if "mmproj" in file_path.name.lower():
                        mmproj_info = self._extract_mmproj_info(file_path)
                        if mmproj_info:
                            mmprojs.append(mmproj_info)
                            self.logger.debug(f"Added mmproj: {mmproj_info['name']}")
                            
                except Exception as e:
                    self.logger.error(f"Error processing {file_path}: {str(e)}")
                    continue
            
            # Sort by name
            mmprojs.sort(key=lambda x: x['name'].lower())
            
            self.logger.info(f"Successfully scanned {len(mmprojs)} mmproj files")
            
        except Exception as e:
            self.logger.error(f"Error scanning directory: {str(e)}", exc_info=True)
        
        return mmprojs
    
    def _extract_model_info(self, file_path: Path) -> Optional[Dict]:
        """
        Extract model information from GGUF file.
        
        Args:
            file_path: Path to GGUF file
            
        Returns:
            Dictionary with model information or None if extraction fails
        """
        try:
            file_size = file_path.stat().st_size
            
            # Extract quantization from filename
            quantization = self._guess_quantization(file_path.name)
            
            return {
                'name': file_path.name,
                'path': str(file_path.absolute()).replace('\\', '/'),
                'size': file_size,
                'size_human': self._format_size(file_size),
                'quantization': quantization
            }
            
        except Exception as e:
            self.logger.error(f"Error extracting model info: {str(e)}")
            return None
    
    def _extract_mmproj_info(self, file_path: Path) -> Optional[Dict]:
        """
        Extract mmproj file information.
        
        Args:
            file_path: Path to mmproj file
            
        Returns:
            Dictionary with mmproj information or None if extraction fails
        """
        try:
            file_size = file_path.stat().st_size
            
            return {
                'name': file_path.name,
                'path': str(file_path.absolute()).replace('\\', '/'),
                'size': file_size,
                'size_human': self._format_size(file_size)
            }
            
        except Exception as e:
            self.logger.error(f"Error extracting mmproj info: {str(e)}")
            return None
    
    def _guess_quantization(self, filename: str) -> Optional[str]:
        """
        Guess quantization type from filename.
        
        Args:
            filename: Model filename
            
        Returns:
            Quantization string (e.g., 'Q4_K_M') or None
        """
        filename_lower = filename.lower()
        
        # Common quantization patterns
        quant_patterns = [
            'q2_k', 'q3_k_s', 'q3_k_m', 'q3_k_l',
            'q4_0', 'q4_1', 'q4_k_s', 'q4_k_m',
            'q5_0', 'q5_1', 'q5_k_s', 'q5_k_m',
            'q6_k', 'q8_0',
            'f16', 'f32'
        ]
        
        for pattern in quant_patterns:
            if pattern in filename_lower:
                return pattern.upper().replace('_', '_')
        
        return None
    
    def _format_size(self, size_bytes: int) -> str:
        """
        Format file size in human-readable format.
        
        Args:
            size_bytes: Size in bytes
            
        Returns:
            Formatted size string (e.g., '5.0 GB')
        """
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.1f} PB"
    
    def validate_model_path(self, path: str) -> bool:
        """
        Validate that a model path exists and is a valid GGUF file.
        
        Args:
            path: Path to model file
            
        Returns:
            True if valid, False otherwise
        """
        try:
            file_path = Path(path)
            
            if not file_path.exists():
                return False
            
            if not file_path.is_file():
                return False
            
            if not file_path.suffix.lower() == '.gguf':
                return False
            
            return True
            
        except Exception:
            return False
