# PURPOSE:      PDF splitter for dividing PDFs into token-sized chunks by pages - NO text extraction
# DEPENDENCIES: PyPDF2, pathlib, typing, logging, math
# VERSION:      1.0.0
# DATE/TIME:    2025-01-XX XX:XX:XX
# DIRECTORY:    extensions/pdf_to_markdown_converter/script_files/script_core/
# NAME OF FILE: pdf_splitter.py
# ENVIRONMENT:  text-generation-webui environment
# TOOL:         Python

# sequenceDiagram
#     participant Splitter
#     participant Analyzer
#     participant PyPDF2
#     participant FileSystem
#     participant ErrorHandler
#     Splitter->>Analyzer: analyze_pdf_tokens()
#     Analyzer-->>Splitter: PDFTokenAnalysis
#     Splitter->>Splitter: calculate_split_points()
#     Splitter->>PyPDF2: extract_pages()
#     PyPDF2->>FileSystem: write_pdf_part()
#     FileSystem-->>Splitter: part_path
#     Splitter-->>Caller: List[PDFPart]

# flowchart TD
#     Start[Split PDF Request] --> Analyze[Analyze PDF tokens]
#     Analyze --> NeedsSplit{Needs splitting?}
#     NeedsSplit -->|No| ReturnOriginal[Return original PDF as single part]
#     NeedsSplit -->|Yes| CalculateSplits[Calculate page ranges]
#     CalculateSplits --> Loop{For each range}
#     Loop --> ExtractPages[Extract page range]
#     ExtractPages --> SavePart[Save as temporary PDF]
#     SavePart --> AddMetadata[Add part metadata]
#     AddMetadata --> NextPart{More parts?}
#     NextPart -->|Yes| Loop
#     NextPart -->|No| ReturnParts[Return list of parts]
#     ReturnOriginal --> End[Complete]
#     ReturnParts --> End

# --- CHANGELOG (latest 10 changes) ---
# [25.01.XX] Initial creation - page-based splitting only

import logging
import math
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
from dataclasses import dataclass
import PyPDF2

@dataclass
class PDFPart:
    """Represents a single part of a split PDF"""
    part_index: int
    part_path: Path
    start_page: int  # 1-indexed for user clarity
    end_page: int    # 1-indexed, inclusive
    page_count: int
    estimated_tokens: int
    is_original: bool = False  # True if this is the original unsplit PDF

class PDFSplitter:
    """
    Splits PDFs into parts based on token limits.
    Splits by page boundaries only - NO text extraction.
    """
    
    def __init__(self, config_manager, token_analyzer=None, error_handler=None):
        """
        Initialize PDF splitter.
        
        Args:
            config_manager: ConfigManager instance
            token_analyzer: Optional PDFTokenAnalyzer instance
            error_handler: Optional ErrorHandler instance
        """
        self.logger = logging.getLogger(__name__)
        self.config_manager = config_manager
        self.token_analyzer = token_analyzer
        self.error_handler = error_handler
        
        # Get configuration
        self.config = config_manager.get_config()
        
        self.logger.info("PDFSplitter initialized")
    
    def split_pdf_by_token_limit(self, 
                                 pdf_path: Path, 
                                 max_tokens: int,
                                 temp_dir: Path) -> List[PDFPart]:
        """
        Split PDF into parts that fit within token limit.
        
        Args:
            pdf_path: Path to PDF file
            max_tokens: Maximum tokens per part
            temp_dir: Directory for temporary files
        
        Returns:
            List of PDFPart objects
        
        Raises:
            RuntimeError: If splitting fails
        """
        pdf_path = Path(pdf_path)
        temp_dir = Path(temp_dir)
        
        # Ensure temp directory exists
        temp_dir.mkdir(parents=True, exist_ok=True)
        
        self.logger.info(f"Splitting PDF: {pdf_path.name}")
        
        # Analyze PDF tokens
        if not self.token_analyzer:
            from .pdf_token_analyzer import PDFTokenAnalyzer
            self.token_analyzer = PDFTokenAnalyzer(self.config_manager, self.error_handler)
        
        analysis = self.token_analyzer.analyze_pdf_tokens(pdf_path, max_tokens)
        
        # If no splitting needed, return original as single part
        if not analysis.needs_splitting:
            self.logger.info(f"PDF fits in single chunk ({analysis.total_tokens_with_margin} tokens)")
            
            return [PDFPart(
                part_index=1,
                part_path=pdf_path,
                start_page=1,
                end_page=analysis.total_pages,
                page_count=analysis.total_pages,
                estimated_tokens=analysis.total_tokens_with_margin,
                is_original=True
            )]
        
        # Calculate split points
        split_ranges = self._calculate_split_points(
            total_pages=analysis.total_pages,
            tokens_per_page=analysis.tokens_per_page_avg,
            max_tokens=max_tokens
        )
        
        self.logger.info(f"Splitting into {len(split_ranges)} parts")
        
        # Extract each part
        parts = []
        for i, (start_page, end_page) in enumerate(split_ranges, 1):
            part_path = self._extract_page_range(
                pdf_path=pdf_path,
                start_page=start_page,
                end_page=end_page,
                output_dir=temp_dir,
                part_index=i
            )
            
            # Calculate estimated tokens for this part
            page_count = end_page - start_page + 1
            estimated_tokens = int(page_count * analysis.tokens_per_page_avg * 
                                  (1 + self.config['conversion']['token_safety_margin_percent'] / 100))
            
            parts.append(PDFPart(
                part_index=i,
                part_path=part_path,
                start_page=start_page,
                end_page=end_page,
                page_count=page_count,
                estimated_tokens=estimated_tokens,
                is_original=False
            ))
            
            self.logger.debug(f"Part {i}: pages {start_page}-{end_page} "
                            f"({page_count} pages, ~{estimated_tokens} tokens)")
        
        self.logger.info(f"Successfully split PDF into {len(parts)} parts")
        return parts
    
    def _calculate_split_points(self, 
                               total_pages: int,
                               tokens_per_page: float,
                               max_tokens: int) -> List[Tuple[int, int]]:
        """
        Calculate optimal page ranges for splitting.
        
        Args:
            total_pages: Total number of pages in PDF
            tokens_per_page: Average tokens per page
            max_tokens: Maximum tokens per part
        
        Returns:
            List of (start_page, end_page) tuples (1-indexed)
        """
        # Account for safety margin in calculations
        margin_multiplier = 1 + (self.config['conversion']['token_safety_margin_percent'] / 100)
        effective_tokens_per_page = tokens_per_page * margin_multiplier
        
        # Calculate pages per part
        pages_per_part = max(1, int(max_tokens / effective_tokens_per_page))
        
        # Ensure we don't have too many tiny parts
        min_pages_per_part = max(1, total_pages // 100)  # Max 100 parts
        pages_per_part = max(pages_per_part, min_pages_per_part)
        
        self.logger.debug(f"Calculated {pages_per_part} pages per part "
                         f"(~{effective_tokens_per_page:.1f} tokens/page)")
        
        # Generate page ranges
        ranges = []
        for start in range(0, total_pages, pages_per_part):
            end = min(start + pages_per_part - 1, total_pages - 1)
            # Convert to 1-indexed for clarity
            ranges.append((start + 1, end + 1))
        
        return ranges
    
    def _extract_page_range(self,
                          pdf_path: Path,
                          start_page: int,
                          end_page: int,
                          output_dir: Path,
                          part_index: int) -> Path:
        """
        Extract page range from PDF and save as new file.
        
        Args:
            pdf_path: Source PDF path
            start_page: Start page (1-indexed)
            end_page: End page (1-indexed, inclusive)
            output_dir: Output directory for part
            part_index: Part number for filename
        
        Returns:
            Path to extracted PDF part
        
        Raises:
            RuntimeError: If extraction fails
        """
        try:
            # Generate output filename
            stem = pdf_path.stem
            output_path = output_dir / f"{stem}_part_{part_index:03d}.pdf"
            
            self.logger.debug(f"Extracting pages {start_page}-{end_page} to {output_path.name}")
            
            # Open source PDF
            with open(pdf_path, 'rb') as input_file:
                pdf_reader = PyPDF2.PdfReader(input_file)
                pdf_writer = PyPDF2.PdfWriter()
                
                # Validate page range
                total_pages = len(pdf_reader.pages)
                if start_page < 1 or end_page > total_pages:
                    raise ValueError(f"Invalid page range {start_page}-{end_page} "
                                   f"for PDF with {total_pages} pages")
                
                # Extract pages (convert to 0-indexed for PyPDF2)
                for page_num in range(start_page - 1, end_page):
                    page = pdf_reader.pages[page_num]
                    pdf_writer.add_page(page)
                
                # Write to output file
                with open(output_path, 'wb') as output_file:
                    pdf_writer.write(output_file)
            
            # Verify file was created
            if not output_path.exists():
                raise RuntimeError(f"Failed to create PDF part: {output_path}")
            
            self.logger.debug(f"Created {output_path.name} ({output_path.stat().st_size} bytes)")
            return output_path
            
        except Exception as e:
            error_msg = f"Failed to extract pages {start_page}-{end_page}: {str(e)}"
            if self.error_handler:
                from ..script_infrastructure.error_handler import ErrorCategory
                self.error_handler.handle_error(
                    RuntimeError(error_msg),
                    ErrorCategory.PDF_PROCESSING,
                    {
                        'pdf_path': str(pdf_path),
                        'start_page': start_page,
                        'end_page': end_page,
                        'part_index': part_index,
                        'error': str(e)
                    }
                )
            else:
                raise RuntimeError(error_msg)
    
    def get_split_metadata(self, parts: List[PDFPart]) -> Dict[str, Any]:
        """
        Get metadata summary for split parts.
        
        Args:
            parts: List of PDF parts
        
        Returns:
            Metadata dictionary
        """
        total_pages = sum(p.page_count for p in parts)
        total_tokens = sum(p.estimated_tokens for p in parts)
        
        return {
            'part_count': len(parts),
            'total_pages': total_pages,
            'total_estimated_tokens': total_tokens,
            'average_pages_per_part': total_pages / len(parts) if parts else 0,
            'average_tokens_per_part': total_tokens / len(parts) if parts else 0,
            'parts': [
                {
                    'index': p.part_index,
                    'filename': p.part_path.name,
                    'pages': f"{p.start_page}-{p.end_page}",
                    'page_count': p.page_count,
                    'estimated_tokens': p.estimated_tokens
                }
                for p in parts
            ]
        }
    
    def cleanup_parts(self, parts: List[PDFPart], keep_original: bool = True) -> int:
        """
        Delete temporary PDF parts.
        
        Args:
            parts: List of PDF parts to clean up
            keep_original: If True, don't delete parts marked as original
        
        Returns:
            Number of files deleted
        """
        deleted_count = 0
        
        for part in parts:
            # Skip original files if requested
            if part.is_original and keep_original:
                self.logger.debug(f"Keeping original file: {part.part_path.name}")
                continue
            
            try:
                if part.part_path.exists():
                    part.part_path.unlink()
                    deleted_count += 1
                    self.logger.debug(f"Deleted temporary file: {part.part_path.name}")
            except Exception as e:
                # Cleanup errors are non-fatal
                self.logger.warning(f"Failed to delete {part.part_path.name}: {str(e)}")
        
        if deleted_count > 0:
            self.logger.info(f"Cleaned up {deleted_count} temporary PDF parts")
        
        return deleted_count

# classDiagram
#     class PDFSplitter {
#         -logger: Logger
#         -config_manager: ConfigManager
#         -token_analyzer: PDFTokenAnalyzer
#         -error_handler: ErrorHandler
#         -config: Dict
#         +__init__(config_manager, token_analyzer, error_handler)
#         +split_pdf_by_token_limit(pdf_path, max_tokens, temp_dir) List[PDFPart]
#         -_calculate_split_points(total_pages, tokens_per_page, max_tokens) List[Tuple]
#         -_extract_page_range(pdf_path, start_page, end_page, output_dir, part_index) Path
#         +get_split_metadata(parts) Dict
#         +cleanup_parts(parts, keep_original) int
#     }
#     class PDFPart {
#         +part_index: int
#         +part_path: Path
#         +start_page: int
#         +end_page: int
#         +page_count: int
#         +estimated_tokens: int
#         +is_original: bool
#     }
#     PDFSplitter --> PDFPart
#     PDFSplitter --> ConfigManager
#     PDFSplitter --> PDFTokenAnalyzer
#     PDFSplitter --> ErrorHandle
    def split_pdf_into_single_pages(self, pdf_path: Path, output_dir: Path, pages_per_part: int = 1) -> List[PDFPart]:
        """
        Split PDF into parts with N pages each.
        For image-based conversion.
        
        Args:
            pdf_path: Path to PDF file
            output_dir: Output directory
            pages_per_part: Number of pages per split file (default: 1)
        """
        try:
            self.logger.info(f"Splitting PDF: {pages_per_part} pages per part ({pdf_path.name})")
            
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # Get page count
            with open(pdf_path, 'rb') as f:
                reader = PyPDF2.PdfReader(f)
                total_pages = len(reader.pages)
            
            num_parts = (total_pages + pages_per_part - 1) // pages_per_part
            self.logger.info(f"Creating {num_parts} PDFs from {total_pages} pages")
            
            parts = []
            part_num = 0
            
            # Create PDFs with N pages each
            for start_page in range(0, total_pages, pages_per_part):
                part_num += 1
                end_page = min(start_page + pages_per_part, total_pages)
                pages_in_part = end_page - start_page
                
                output_path = output_dir / f"{pdf_path.stem}_part_{part_num:04d}.pdf"
                
                # Write pages to part
                writer = PyPDF2.PdfWriter()
                with open(pdf_path, 'rb') as f:
                    reader = PyPDF2.PdfReader(f)
                    for page_idx in range(start_page, end_page):
                        writer.add_page(reader.pages[page_idx])
                    
                    with open(output_path, 'wb') as out_f:
                        writer.write(out_f)
                
                part = PDFPart(
                    part_index=part_num,
                    part_path=output_path,
                    start_page=start_page + 1,
                    end_page=end_page,
                    page_count=pages_in_part,
                    estimated_tokens=3000 * pages_in_part,
                    is_original=False
                )
                parts.append(part)
                
                if part_num % 50 == 0:
                    self.logger.info(f"Created {part_num}/{num_parts} parts")
            
            self.logger.info(f"Split complete: {len(parts)} parts created")
            return parts
            
        except Exception as e:
            error_msg = f"Page splitting failed: {str(e)}"
            self.logger.error(error_msg, exc_info=True)
            if self.error_handler:
                from ..script_infrastructure.error_handler import ErrorCategory
                self.error_handler.handle_error(
                    RuntimeError(error_msg),
                    ErrorCategory.PDF_PROCESSING,
                    {'pdf_path': str(pdf_path), 'error': str(e)}
                )
            else:
                raise RuntimeError(error_msg)
    
