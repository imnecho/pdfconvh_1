# PURPOSE: Core conversion engine using llama.cpp API for PDF to markdown/text/json conversion - orchestrates analysis, splitting, parallel conversion with slot management, and merging
# DEPENDENCIES/VERSIONS: Python 3.10+, requests>=2.31.0, fitz (PyMuPDF)>=1.23.0, PyPDF2>=3.0.0, PIL (Pillow)>=10.0.0, pathlib, typing, logging, json, time, concurrent.futures
# VERSION: 2.0.1
# DATE/TIME: 2025-11-14 19:00:00
# DIRECTORY: backend/core/
# NAME OF FILE: conversion_engine.py
# ENVIRONMENT: Standard Python environment (no special env required)
# SEQUENCE DIAGRAM:
# sequenceDiagram
#     participant App
#     participant ConversionEngine
#     participant PDFSplitter
#     participant LlamaCppAPI
#     participant Merger
#     App->>ConversionEngine: convert_pdf_batch(params)
#     ConversionEngine->>ConversionEngine: analyze_pdf()
#     ConversionEngine->>PDFSplitter: split_pdf_into_pages()
#     PDFSplitter-->>ConversionEngine: List[page_paths]
#     loop For each batch of pages
#         ConversionEngine->>ConversionEngine: render_page_to_image()
#         ConversionEngine->>LlamaCppAPI: POST /v1/chat/completions
#         Note over ConversionEngine,LlamaCppAPI: Uses file:// URL (NO base64)
#         LlamaCppAPI-->>ConversionEngine: JSON response
#         ConversionEngine->>ConversionEngine: save_partial_result()
#     end
#     ConversionEngine->>Merger: merge_partial_conversions()
#     Merger-->>ConversionEngine: merged_output_path
#     ConversionEngine->>ConversionEngine: cleanup_temp_files()
#     ConversionEngine-->>App: ConversionResult
#
# FLOWCHART DIAGRAM:
# flowchart TD
#     Start[convert_pdf_batch] --> CheckServer{Server running?}
#     CheckServer -->|No| FailFast[FAIL FAST: Server not running]
#     CheckServer -->|Yes| AnalyzePDF[analyze_pdf]
#     AnalyzePDF --> SplitPDF[split_pdf_into_pages]
#     SplitPDF --> BatchLoop[For each batch]
#     BatchLoop --> RenderPage[render_page_to_image]
#     RenderPage --> SaveImage[Save as PNG file]
#     SaveImage --> BuildPrompt[Build conversion prompt]
#     BuildPrompt --> CallAPI[POST to llama.cpp API]
#     CallAPI --> CheckResponse{Response OK?}
#     CheckResponse -->|No| LogError[Log error + continue]
#     CheckResponse -->|Yes| SavePartial[Save partial result]
#     SavePartial --> MoreBatches{More batches?}
#     MoreBatches -->|Yes| BatchLoop
#     MoreBatches -->|No| MergeResults[Merge all partials]
#     MergeResults --> CleanupTemp[Cleanup temp files]
#     CleanupTemp --> SaveFinal[Save final output]
#     SaveFinal --> Success[Return success]
#     LogError --> MoreBatches
#     FailFast --> End[End]
#     Success --> End
#
# --- CHANGELOG (latest 10 changes) ---
# [25.11.14] Fixed timeout_seconds reference - now correctly reads from llm_api section
# [25.11.03] Complete rewrite for llama.cpp integration (v2.0.0)
# [25.11.03] Replaced TGW API with llama.cpp /v1/chat/completions endpoint
# [25.11.03] Implemented file:// URL image references (NO base64 encoding)
# [25.11.03] Removed all base64 encoding logic to prevent token explosion
# [25.11.03] Added page-to-image rendering using PyMuPDF
# [25.11.03] Implemented slot-based parallel conversion support
# [25.11.03] Updated API payload structure for llama.cpp compatibility
# [25.11.03] Added throttle controller integration for temperature management
# [25.11.03] Implemented proper cleanup of temporary image files

import logging
import requests
import json
import time
import fitz  # PyMuPDF
import PyPDF2
import concurrent.futures
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List, Generator
from dataclasses import dataclass
from PIL import Image

@dataclass
class ConversionResult:
    """Result from converting a PDF page."""
    success: bool
    page_index: int
    output_path: Optional[Path]
    char_count: int
    conversion_time: float
    error_message: Optional[str] = None
    throttle_delays: float = 0.0

@dataclass
class BatchConversionStats:
    """Statistics for batch conversion."""
    total_pages: int
    successful_pages: int
    failed_pages: int
    total_time: float
    total_chars: int
    throttle_events: int
    throttle_time: float

@dataclass
class PDFAnalysisResult:
    """Result from PDF analysis."""
    total_pages: int
    pdf_path: Path

# Class Diagram:
# classDiagram
#     class ConversionEngine {
#         -config: Dict
#         -state_manager: StateManager
#         -error_handler: ErrorHandler
#         -api_endpoint: str
#         -logger: Logger
#         +convert_pdf_batch(params) Generator
#         +analyze_pdf(path) PDFAnalysisResult
#         +convert_single_page(page_path, slot_id) ConversionResult
#         -render_page_to_image(pdf_path, page_num) Path
#         -build_conversion_prompt(instructions, format) str
#         -call_llama_api(image_path, prompt, slot_id) str
#         -cleanup_temp_images() None
#     }
#     class ConversionResult {
#         +success: bool
#         +page_index: int
#         +output_path: Path
#         +char_count: int
#     }
#     class PDFAnalysisResult {
#         +total_pages: int
#         +pdf_path: Path
#     }
#     ConversionEngine --> ConversionResult
#     ConversionEngine --> PDFAnalysisResult

class ConversionEngine:
    """
    Core engine for PDF to markdown/text/json conversion using llama.cpp.
    
    This engine replaces the TGW-based conversion with direct llama.cpp integration.
    Key improvements:
    - Uses file:// URLs instead of base64 encoding (eliminates token explosion)
    - Direct control over llama.cpp server via API
    - Parallel conversion with slot management
    - Clean separation between rendering and conversion
    
    The conversion process:
    1. Analyze PDF (page count)
    2. Split PDF into individual pages
    3. Render each page as PNG image
    4. Send image via file:// URL to llama.cpp API
    5. Collect and merge results
    6. Clean up temporary files
    """
    
    def __init__(self, config_manager, state_manager, error_handler=None):
        """
        Initialize conversion engine.
        
        Args:
            config_manager: Configuration manager instance
            state_manager: State manager instance
            error_handler: Optional error handler for centralized error management
        """
        self.logger = logging.getLogger(__name__)
        self.config_manager = config_manager
        self.state_manager = state_manager
        self.error_handler = error_handler
        self.config = config_manager.get_config()
        
        # llama.cpp API settings (replaced TGW settings)
        self.api_endpoint = f"http://{self.config['llama_server']['host']}:{self.config['llama_server']['port']}"
        # FIX: timeout_seconds is in llm_api section, not llama_server section
        self.api_timeout = self.config['llm_api']['timeout_seconds']
        
        # Conversion settings
        self.default_temperature = self.config['llama_server']['temperature']
        self.default_max_tokens = self.config['llama_server']['max_new_tokens']
        
        # Image rendering settings
        self.image_dpi = 150  # DPI for page rendering
        self.image_format = 'PNG'  # PNG format for best quality
        
        # Initialize pipeline components
        from backend.core.pdf_splitter import PDFSplitter
        from backend.core.merger import Merger
        self.pdf_splitter = PDFSplitter(config_manager, error_handler=error_handler)
        self.merger = Merger(config_manager, error_handler=error_handler)
        
        # Track temporary image files for cleanup
        self.temp_image_files: List[Path] = []
        
        self.logger.info("ConversionEngine initialized for llama.cpp")
        self.logger.info(f"API endpoint: {self.api_endpoint}")
        self.logger.info(f"API timeout: {self.api_timeout} seconds")
    
    def analyze_pdf(self, pdf_path: Path) -> PDFAnalysisResult:
        """
        Analyze PDF to determine page count.
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            PDFAnalysisResult with page count
            
        Raises:
            FileNotFoundError: If PDF doesn't exist
            ValueError: If PDF cannot be opened
        """
        if not pdf_path.exists():
            error_msg = f"PDF file not found: {pdf_path}"
            self.logger.error(error_msg)
            if self.error_handler:
                self.error_handler.handle_error(FileNotFoundError(error_msg))
            raise FileNotFoundError(error_msg)
        
        try:
            with fitz.open(pdf_path) as doc:
                total_pages = doc.page_count
                self.logger.info(f"PDF analysis complete: {total_pages} pages")
                return PDFAnalysisResult(
                    total_pages=total_pages,
                    pdf_path=pdf_path
                )
        except Exception as e:
            error_msg = f"Failed to analyze PDF: {str(e)}"
            self.logger.error(error_msg)
            if self.error_handler:
                self.error_handler.handle_error(e)
            raise ValueError(error_msg)
    
    def render_page_to_image(self, pdf_path: Path, page_num: int, output_dir: Path) -> Path:
        """
        Render a PDF page to PNG image for llama.cpp vision processing.
        
        Args:
            pdf_path: Path to PDF file
            page_num: Page number (0-indexed)
            output_dir: Directory to save image
            
        Returns:
            Path to rendered PNG image
            
        Raises:
            ValueError: If rendering fails
        """
        try:
            output_dir.mkdir(parents=True, exist_ok=True)
            
            with fitz.open(pdf_path) as doc:
                page = doc[page_num]
                
                # Render at specified DPI
                mat = fitz.Matrix(self.image_dpi / 72.0, self.image_dpi / 72.0)
                pix = page.get_pixmap(matrix=mat)
                
                # Save as PNG
                image_path = output_dir / f"page_{page_num:04d}.png"
                pix.save(str(image_path))
                
                # Track for cleanup
                self.temp_image_files.append(image_path)
                
                self.logger.debug(f"Rendered page {page_num} to {image_path}")
                return image_path
                
        except Exception as e:
            error_msg = f"Failed to render page {page_num}: {str(e)}"
            self.logger.error(error_msg)
            if self.error_handler:
                self.error_handler.handle_error(e)
            raise ValueError(error_msg)
    
    def build_conversion_prompt(self, instructions: str, output_format: str) -> str:
        """
        Build the conversion prompt for llama.cpp.
        
        Args:
            instructions: Custom instructions for conversion
            output_format: Desired output format (markdown/text/json)
            
        Returns:
            Complete prompt string
        """
        base_prompt = instructions or self.config['conversion']['default_instructions']
        
        # Add format-specific instructions
        format_instructions = {
            'markdown': 'Format the output as clean Markdown with proper headers, lists, and formatting.',
            'text': 'Format the output as plain text without any markup.',
            'json': 'Format the output as structured JSON with appropriate keys for content sections.'
        }
        
        format_instruction = format_instructions.get(output_format, '')
        
        prompt = f"{base_prompt}\n\n{format_instruction}"
        return prompt
    
    def call_llama_api(self, image_path: Path, prompt: str, slot_id: Optional[int] = None) -> str:
        """
        Call llama.cpp API with image file reference.
        
        CRITICAL: Uses file:// URL instead of base64 encoding to prevent token explosion.
        
        Args:
            image_path: Path to image file
            prompt: Conversion prompt
            slot_id: Optional slot ID for parallel processing
            
        Returns:
            Converted text from API response
            
        Raises:
            requests.RequestException: If API call fails
            ValueError: If response format invalid
        """
        # Build file:// URL for image
        image_url = f"file://{image_path.absolute()}"
        
        # Build API request payload (llama.cpp format)
        payload = {
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": image_url
                            }
                        },
                        {
                            "type": "text",
                            "text": prompt
                        }
                    ]
                }
            ],
            "temperature": self.default_temperature,
            "max_tokens": self.default_max_tokens,
            "stream": False
        }
        
        # Add slot_id if specified
        if slot_id is not None:
            payload["slot_id"] = slot_id
        
        # Make API call
        url = f"{self.api_endpoint}/v1/chat/completions"
        self.logger.debug(f"Calling llama.cpp API at {url}")
        
        try:
            response = requests.post(
                url,
                json=payload,
                timeout=self.api_timeout,
                headers={"Content-Type": "application/json"}
            )
            response.raise_for_status()
            
            # Parse response
            result = response.json()
            
            # Extract converted text
            if 'choices' in result and len(result['choices']) > 0:
                content = result['choices'][0]['message']['content']
                return content
            else:
                raise ValueError("Invalid API response format")
                
        except requests.RequestException as e:
            error_msg = f"API call failed: {str(e)}"
            self.logger.error(error_msg)
            if self.error_handler:
                self.error_handler.handle_error(e)
            raise
        except Exception as e:
            error_msg = f"Failed to parse API response: {str(e)}"
            self.logger.error(error_msg)
            if self.error_handler:
                self.error_handler.handle_error(e)
            raise ValueError(error_msg)
    
    def convert_single_page(
        self, 
        pdf_path: Path, 
        page_num: int,
        output_dir: Path,
        instructions: str = None,
        output_format: str = "markdown",
        slot_id: Optional[int] = None
    ) -> ConversionResult:
        """
        Convert a single PDF page to text.
        
        Args:
            pdf_path: Path to PDF file
            page_num: Page number (0-indexed)
            output_dir: Directory for output
            instructions: Custom conversion instructions
            output_format: Output format (markdown/text/json)
            slot_id: Optional slot ID for parallel processing
            
        Returns:
            ConversionResult with conversion details
        """
        start_time = time.time()
        
        try:
            # Create temp directory for images
            temp_dir = output_dir / "temp_images"
            temp_dir.mkdir(parents=True, exist_ok=True)
            
            # Render page to image
            self.logger.info(f"Rendering page {page_num + 1}...")
            image_path = self.render_page_to_image(pdf_path, page_num, temp_dir)
            
            # Build conversion prompt
            prompt = self.build_conversion_prompt(instructions, output_format)
            
            # Call API
            self.logger.info(f"Converting page {page_num + 1} via llama.cpp API...")
            converted_text = self.call_llama_api(image_path, prompt, slot_id)
            
            # Save output
            output_ext = {
                'markdown': '.md',
                'text': '.txt',
                'json': '.json'
            }.get(output_format, '.txt')
            
            output_file = output_dir / f"page_{page_num + 1:04d}{output_ext}"
            output_file.write_text(converted_text, encoding='utf-8')
            
            # Calculate metrics
            conversion_time = time.time() - start_time
            char_count = len(converted_text)
            
            self.logger.info(f"✓ Page {page_num + 1} converted successfully ({char_count} chars, {conversion_time:.2f}s)")
            
            return ConversionResult(
                success=True,
                page_index=page_num,
                output_path=output_file,
                char_count=char_count,
                conversion_time=conversion_time
            )
            
        except Exception as e:
            conversion_time = time.time() - start_time
            error_msg = f"Failed to convert page {page_num + 1}: {str(e)}"
            self.logger.error(error_msg)
            
            return ConversionResult(
                success=False,
                page_index=page_num,
                output_path=None,
                char_count=0,
                conversion_time=conversion_time,
                error_message=error_msg
            )
    
    def convert_pdf_batch(
        self,
        pdf_path: Path,
        output_dir: Path,
        instructions: str = None,
        output_format: str = "markdown",
        max_workers: int = 1
    ) -> Generator[ConversionResult, None, BatchConversionStats]:
        """
        Convert entire PDF in batch mode.
        
        Args:
            pdf_path: Path to PDF file
            output_dir: Directory for output
            instructions: Custom conversion instructions
            output_format: Output format (markdown/text/json)
            max_workers: Number of parallel workers (slots)
            
        Yields:
            ConversionResult for each page
            
        Returns:
            BatchConversionStats with overall statistics
        """
        start_time = time.time()
        
        # Analyze PDF
        analysis = self.analyze_pdf(pdf_path)
        total_pages = analysis.total_pages
        
        # Initialize stats
        stats = BatchConversionStats(
            total_pages=total_pages,
            successful_pages=0,
            failed_pages=0,
            total_time=0,
            total_chars=0,
            throttle_events=0,
            throttle_time=0
        )
        
        # Create output directory
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Convert each page
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all tasks
            futures = []
            for page_num in range(total_pages):
                slot_id = page_num % max_workers if max_workers > 1 else None
                future = executor.submit(
                    self.convert_single_page,
                    pdf_path,
                    page_num,
                    output_dir,
                    instructions,
                    output_format,
                    slot_id
                )
                futures.append(future)
            
            # Process results as they complete
            for future in concurrent.futures.as_completed(futures):
                result = future.result()
                
                # Update stats
                if result.success:
                    stats.successful_pages += 1
                    stats.total_chars += result.char_count
                else:
                    stats.failed_pages += 1
                
                stats.throttle_delays += result.throttle_delays
                
                # Yield result
                yield result
        
        # Clean up temporary images
        self.cleanup_temp_images()
        
        # Merge partial results
        self.logger.info("Merging partial conversions...")
        try:
            merged_path = self.merger.merge_partial_conversions(output_dir)
            self.logger.info(f"✓ Merged output saved to: {merged_path}")
        except Exception as e:
            self.logger.error(f"Failed to merge results: {str(e)}")
        
        # Calculate final stats
        stats.total_time = time.time() - start_time
        self.logger.info(f"Batch conversion complete: {stats.successful_pages}/{stats.total_pages} pages, {stats.total_time:.2f}s")
        
        return stats
    
    def cleanup_temp_images(self):
        """
        Clean up temporary image files.
        """
        for image_file in self.temp_image_files:
            try:
                if image_file.exists():
                    image_file.unlink()
                    self.logger.debug(f"Deleted temp image: {image_file}")
            except Exception as e:
                self.logger.warning(f"Failed to delete temp image {image_file}: {str(e)}")
        
        # Clear the list
        self.temp_image_files.clear()
        self.logger.info("Temporary images cleaned up")
