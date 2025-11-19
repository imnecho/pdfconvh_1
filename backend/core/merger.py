# PURPOSE:      Merger for combining partial conversions with STRICT validation - NO post-processing
# DEPENDENCIES: pathlib, typing, logging, re
# VERSION:      1.0.0
# DATE/TIME:    2025-01-XX XX:XX:XX
# DIRECTORY:    extensions/pdf_to_markdown_converter/script_files/script_core/
# NAME OF FILE: merger.py
# ENVIRONMENT:  text-generation-webui environment
# TOOL:         Python

# sequenceDiagram
#     participant Merger
#     participant FileSystem
#     participant Validator
#     participant ErrorHandler
#     participant StateManager
#     Merger->>FileSystem: read_partial_files()
#     FileSystem-->>Merger: partial_contents
#     Merger->>Merger: concatenate_parts()
#     Merger->>Validator: validate_merge()
#     Validator->>Validator: check_page_count()
#     Validator->>Validator: check_char_count()
#     Validator-->>Merger: validation_result
#     Merger->>StateManager: update_validation_status()
#     Merger->>FileSystem: save_merged_file()
#     FileSystem-->>Merger: output_path
#     Merger-->>Caller: MergeResult

# flowchart TD
#     Start[Merge Request] --> ReadParts[Read all partial files]
#     ReadParts --> CheckFiles{All files exist?}
#     CheckFiles -->|No| RaiseError[FAIL: Missing partial files]
#     CheckFiles -->|Yes| Concatenate[Concatenate in order]
#     Concatenate --> CountPages[Count page markers]
#     CountPages --> CountChars[Count total characters]
#     CountChars --> Validate{Validation}
#     Validate --> CheckPageMatch{Pages match?}
#     CheckPageMatch -->|No| ValidationFail[FAIL: Page count mismatch]
#     CheckPageMatch -->|Yes| CheckCharMatch{Chars match?}
#     CheckCharMatch -->|No| CheckTolerance{Within tolerance?}
#     CheckTolerance -->|No| ValidationFail
#     CheckTolerance -->|Yes| SaveFile[Save merged file]
#     CheckCharMatch -->|Yes| SaveFile
#     SaveFile --> Success[Return success]
#     ValidationFail --> DetailedError[Return detailed error]
#     RaiseError --> Stop[STOP]

# --- CHANGELOG (latest 10 changes) ---
# [25.01.XX] Initial creation - STRICT validation only, NO post-processing

import logging
import re
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass

@dataclass
class PartialMetadata:
    """Metadata for a partial conversion file"""
    part_index: int
    file_path: Path
    char_count: int
    page_markers: List[str]
    page_count: int

@dataclass
class ValidationResult:
    """Result of merge validation"""
    success: bool
    expected_pages: int
    actual_pages: int
    expected_chars: int
    actual_chars: int
    char_difference: int
    char_tolerance: int
    errors: List[str]
    warnings: List[str]

@dataclass
class MergeResult:
    """Result of merge operation"""
    success: bool
    output_path: Optional[Path]
    validation: ValidationResult
    merged_char_count: int
    error_message: Optional[str] = None

class Merger:
    """
    Merges partial conversions with STRICT validation.
    NO post-processing - only concatenation and validation.
    """
    
    def __init__(self, config_manager, error_handler=None):
        """
        Initialize merger.
        
        Args:
            config_manager: ConfigManager instance
            error_handler: Optional ErrorHandler instance
        """
        self.logger = logging.getLogger(__name__)
        self.config_manager = config_manager
        self.error_handler = error_handler
        
        # Get configuration
        self.config = config_manager.get_config()
        self.require_page_match = self.config['validation']['require_page_count_match']
        self.require_char_match = self.config['validation']['require_char_count_match']
        self.char_tolerance_percent = self.config['validation']['char_count_tolerance_percent']
        
        self.logger.info(f"Merger initialized with {self.char_tolerance_percent}% char tolerance")
    
    def merge_partial_conversions(self,
                                 partial_files: List[Path],
                                 output_path: Path,
                                 expected_metadata: Dict[str, Any],
                                 output_format: str = 'markdown') -> MergeResult:
        """
        Merge partial conversions with STRICT validation.
        
        Args:
            partial_files: List of partial conversion files in order
            output_path: Path for final merged file
            expected_metadata: Expected counts for validation
            output_format: Output format (markdown/text/json)
        
        Returns:
            MergeResult with validation details
        """
        try:
            self.logger.info(f"Merging {len(partial_files)} partial files")
            
            # Read and analyze partial files
            partial_metadata = self._analyze_partial_files(partial_files, output_format)
            
            # Concatenate content
            merged_content = self._concatenate_parts(partial_metadata)
            
            # Validate merge
            validation_result = self._validate_merge(
                merged_content=merged_content,
                partial_metadata=partial_metadata,
                expected_metadata=expected_metadata,
                output_format=output_format
            )
            
            # Check validation result
            if not validation_result.success:
                # FAIL FAST - validation failed
                error_msg = self._format_validation_error(validation_result)
                
                if self.error_handler:
                    from ..script_infrastructure.error_handler import ErrorCategory
                    self.error_handler.handle_error(
                        RuntimeError(error_msg),
                        ErrorCategory.MERGE,
                        {
                            'validation_result': validation_result.__dict__,
                            'output_path': str(output_path)
                        }
                    )
                else:
                    raise RuntimeError(error_msg)
            
            # Validation passed - save file
            self._save_merged_file(merged_content, output_path)
            
            self.logger.info(f"Merge successful: {len(merged_content)} chars, "
                           f"validation passed")
            
            return MergeResult(
                success=True,
                output_path=output_path,
                validation=validation_result,
                merged_char_count=len(merged_content)
            )
            
        except Exception as e:
            # Already handled by error handler if available
            return MergeResult(
                success=False,
                output_path=None,
                validation=ValidationResult(
                    success=False,
                    expected_pages=0,
                    actual_pages=0,
                    expected_chars=0,
                    actual_chars=0,
                    char_difference=0,
                    char_tolerance=0,
                    errors=[str(e)],
                    warnings=[]
                ),
                merged_char_count=0,
                error_message=str(e)
            )
    
    def _analyze_partial_files(self, 
                              partial_files: List[Path],
                              output_format: str) -> List[PartialMetadata]:
        """
        Read and analyze partial files.
        
        Args:
            partial_files: List of file paths
            output_format: File format
        
        Returns:
            List of metadata for each partial
        
        Raises:
            RuntimeError: If files cannot be read
        """
        metadata_list = []
        
        for i, file_path in enumerate(partial_files, 1):
            if not file_path.exists():
                raise FileNotFoundError(f"Partial file not found: {file_path}")
            
            try:
                # Read file content
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Extract page markers
                page_markers = self._extract_page_markers(content)
                
                # Create metadata
                metadata = PartialMetadata(
                    part_index=i,
                    file_path=file_path,
                    char_count=len(content),
                    page_markers=page_markers,
                    page_count=len(page_markers)
                )
                
                metadata_list.append(metadata)
                
                self.logger.debug(f"Part {i}: {metadata.char_count} chars, "
                                f"{metadata.page_count} page markers")
                
            except Exception as e:
                raise RuntimeError(f"Failed to read {file_path.name}: {str(e)}")
        
        return metadata_list
    
    def _concatenate_parts(self, partial_metadata: List[PartialMetadata]) -> str:
        """
        Concatenate partial files in order.
        
        Args:
            partial_metadata: List of partial metadata
        
        Returns:
            Concatenated content
        """
        parts = []
        
        for metadata in partial_metadata:
            with open(metadata.file_path, 'r', encoding='utf-8') as f:
                content = f.read()
                parts.append(content)
        
        # Simple concatenation with newline separator
        # NO post-processing or reformatting
        merged = '\n\n'.join(parts)
        
        self.logger.debug(f"Concatenated {len(parts)} parts into {len(merged)} chars")
        return merged
    
    def _validate_merge(self,
                       merged_content: str,
                       partial_metadata: List[PartialMetadata],
                       expected_metadata: Dict[str, Any],
                       output_format: str) -> ValidationResult:
        """
        Validate merged content against expectations.
        
        Args:
            merged_content: Merged text
            partial_metadata: Metadata from partials
            expected_metadata: Expected values
            output_format: Output format
        
        Returns:
            ValidationResult with detailed diagnostics
        """
        errors = []
        warnings = []
        
        # Calculate expected values from partials
        expected_chars = sum(m.char_count for m in partial_metadata)
        expected_pages = sum(m.page_count for m in partial_metadata)
        
        # Get actual values from merged content
        actual_chars = len(merged_content)
        actual_pages = len(self._extract_page_markers(merged_content))
        
        # Calculate tolerance
        char_tolerance = int(expected_chars * (self.char_tolerance_percent / 100))
        char_difference = abs(actual_chars - expected_chars)
        
        # Validation Check 1: Page count (if applicable)
        if self.require_page_match and output_format in ['markdown', 'text']:
            if expected_pages > 0 and actual_pages != expected_pages:
                errors.append(
                    f"Page count mismatch: expected {expected_pages}, got {actual_pages}\n"
                    f"  Missing pages: {expected_pages - actual_pages}\n"
                    f"  Page counts by part: {[m.page_count for m in partial_metadata]}"
                )
        
        # Validation Check 2: Character count
        if self.require_char_match:
            if char_difference > char_tolerance:
                errors.append(
                    f"Character count mismatch exceeds tolerance:\n"
                    f"  Expected: {expected_chars} chars\n"
                    f"  Actual: {actual_chars} chars\n" 
                    f"  Difference: {char_difference} chars ({(char_difference/expected_chars)*100:.1f}%)\n"
                    f"  Tolerance: {char_tolerance} chars ({self.char_tolerance_percent}%)\n"
                    f"  Char counts by part: {[m.char_count for m in partial_metadata]}"
                )
            elif char_difference > 0:
                warnings.append(
                    f"Minor character difference within tolerance: "
                    f"{char_difference} chars ({(char_difference/expected_chars)*100:.2f}%)"
                )
        
        # Validation Check 3: Check for obvious truncation
        if merged_content.endswith('...') or merged_content.endswith('…'):
            warnings.append("Merged content appears to end with ellipsis - possible truncation")
        
        # Check for missing parts
        part_indices = [m.part_index for m in partial_metadata]
        expected_indices = list(range(1, len(partial_metadata) + 1))
        if part_indices != expected_indices:
            missing = set(expected_indices) - set(part_indices)
            errors.append(f"Missing parts: {sorted(missing)}")
        
        # Determine success
        success = len(errors) == 0
        
        return ValidationResult(
            success=success,
            expected_pages=expected_pages,
            actual_pages=actual_pages,
            expected_chars=expected_chars,
            actual_chars=actual_chars,
            char_difference=char_difference,
            char_tolerance=char_tolerance,
            errors=errors,
            warnings=warnings
        )
    
    def _extract_page_markers(self, content: str) -> List[str]:
        """
        Extract page break markers from content.
        
        Args:
            content: Text content
        
        Returns:
            List of page markers found
        """
        # Pattern for page markers: [PAGE_BREAK_X_Y] where X is part, Y is page
        pattern = r'\[PAGE_BREAK_\d+_\d+\]'
        markers = re.findall(pattern, content)
        
        return markers
    
    def _format_validation_error(self, validation: ValidationResult) -> str:
        """
        Format validation errors into detailed message.
        
        Args:
            validation: ValidationResult
        
        Returns:
            Formatted error message
        """
        lines = [
            "Merge validation FAILED",
            "=" * 50
        ]
        
        if validation.errors:
            lines.append("\nERRORS:")
            for error in validation.errors:
                lines.append(f"  • {error}")
        
        if validation.warnings:
            lines.append("\nWARNINGS:")
            for warning in validation.warnings:
                lines.append(f"  • {warning}")
        
        lines.extend([
            "\nVALIDATION SUMMARY:",
            f"  Pages: {validation.actual_pages}/{validation.expected_pages}",
            f"  Characters: {validation.actual_chars}/{validation.expected_chars}",
            f"  Char difference: {validation.char_difference} "
            f"({(validation.char_difference/validation.expected_chars)*100:.1f}%)",
            f"  Tolerance: {validation.char_tolerance} chars",
            "\nACTION: Fix the conversion issues above before continuing."
        ])
        
        return "\n".join(lines)
    
    def _save_merged_file(self, content: str, output_path: Path) -> None:
        """
        Save merged content to file.
        
        Args:
            content: Merged content
            output_path: Output file path
        
        Raises:
            RuntimeError: If save fails
        """
        try:
            # Ensure directory exists
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Save file
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            # Verify file was created
            if not output_path.exists():
                raise RuntimeError(f"Failed to create merged file: {output_path}")
            
            self.logger.info(f"Merged file saved: {output_path.name} "
                           f"({output_path.stat().st_size} bytes)")
            
        except Exception as e:
            raise RuntimeError(f"Failed to save merged file: {str(e)}")
    
    def count_pages_in_content(self, content: str, format: str) -> int:
        """
        Count pages in content based on format.
        
        Args:
            content: Text content
            format: Content format
        
        Returns:
            Page count (-1 if not applicable)
        """
        if format in ['markdown', 'text']:
            # Count page markers
            markers = self._extract_page_markers(content)
            return len(markers)
        else:
            # Not applicable for JSON
            return -1

# classDiagram
#     class Merger {
#         -logger: Logger
#         -config_manager: ConfigManager
#         -error_handler: ErrorHandler
#         -require_page_match: bool
#         -require_char_match: bool
#         -char_tolerance_percent: float
#         +__init__(config_manager, error_handler)
#         +merge_partial_conversions(partial_files, output_path, expected_metadata, output_format) MergeResult
#         -_analyze_partial_files(partial_files, output_format) List[PartialMetadata]
#         -_concatenate_parts(partial_metadata) str
#         -_validate_merge(merged_content, partial_metadata, expected_metadata, output_format) ValidationResult
#         -_extract_page_markers(content) List[str]
#         -_format_validation_error(validation) str
#         -_save_merged_file(content, output_path) None
#         +count_pages_in_content(content, format) int
#     }
#     class PartialMetadata {
#         +part_index: int
#         +file_path: Path
#         +char_count: int
#         +page_markers: List[str]
#         +page_count: int
#     }
#     class ValidationResult {
#         +success: bool
#         +expected_pages: int
#         +actual_pages: int
#         +expected_chars: int
#         +actual_chars: int
#         +char_difference: int
#         +char_tolerance: int
#         +errors: List[str]
#         +warnings: List[str]
#     }
#     class MergeResult {
#         +success: bool
#         +output_path: Path
#         +validation: ValidationResult
#         +merged_char_count: int
#         +error_message: str
#     }
#     Merger --> PartialMetadata
#     Merger --> ValidationResult
#     Merger --> MergeResult
#     Merger --> ConfigManager
#     Merger --> ErrorHandler