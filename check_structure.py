#!/usr/bin/env python
"""
Diagnostic script to check project structure and help fix import issues
"""

import os
import sys
from pathlib import Path

def check_project_structure():
    """Check what files are present in the project directory"""
    
    print("=" * 60)
    print("PDF to Markdown Converter - Project Structure Check")
    print("=" * 60)
    
    # Get current directory
    current_dir = Path.cwd()
    print(f"\nCurrent directory: {current_dir}")
    
    # Check Python version
    print(f"\nPython version: {sys.version}")
    
    # List all Python files
    print("\n--- Python files in root directory ---")
    py_files = list(current_dir.glob("*.py"))
    for f in sorted(py_files):
        size = f.stat().st_size
        print(f"  {f.name:<30} ({size:,} bytes)")
    
    # Check for required modules
    print("\n--- Checking for required modules ---")
    required_modules = [
        "config_manager.py",
        "state_manager.py", 
        "error_handler.py",
        "routes.py",
        "model_scanner.py",
        "system_monitor.py",
        "llama_server_manager.py",
        "conversion_engine.py"
    ]
    
    missing = []
    present = []
    
    for module in required_modules:
        module_path = current_dir / module
        if module_path.exists():
            present.append(module)
            print(f"  ✓ {module}")
        else:
            missing.append(module)
            print(f"  ✗ {module} - MISSING!")
    
    # Check for HTML templates
    print("\n--- HTML templates ---")
    html_files = list(current_dir.glob("*.html"))
    for f in sorted(html_files):
        print(f"  {f.name}")
    
    # Check for JavaScript files
    print("\n--- JavaScript files ---")
    js_files = list(current_dir.glob("*.js"))
    for f in sorted(js_files):
        print(f"  {f.name}")
    
    # Check for directories
    print("\n--- Directories ---")
    dirs = [d for d in current_dir.iterdir() if d.is_dir() and not d.name.startswith('.')]
    for d in sorted(dirs):
        print(f"  {d.name}/")
    
    # Check if any files are in subdirectories
    backend_dir = current_dir / "backend"
    frontend_dir = current_dir / "frontend"
    
    if backend_dir.exists():
        print("\n--- Files in backend/ directory ---")
        for f in backend_dir.rglob("*.py"):
            print(f"  {f.relative_to(current_dir)}")
    
    if frontend_dir.exists():
        print("\n--- Files in frontend/ directory ---")
        for f in frontend_dir.rglob("*.py"):
            print(f"  {f.relative_to(current_dir)}")
    
    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    
    if missing:
        print(f"\n⚠️  Missing {len(missing)} required module(s):")
        for m in missing:
            print(f"   - {m}")
        print("\nYou need to ensure these files are in the root directory.")
    else:
        print("\n✓ All required modules are present")
    
    # Check if imports will work
    print("\n--- Testing imports ---")
    for module_name in ["config_manager", "state_manager", "error_handler"]:
        try:
            __import__(module_name)
            print(f"  ✓ Successfully imported {module_name}")
        except ImportError as e:
            print(f"  ✗ Failed to import {module_name}: {e}")
    
    # Recommendations
    print("\n" + "=" * 60)
    print("RECOMMENDATIONS")
    print("=" * 60)
    
    if backend_dir.exists() or frontend_dir.exists():
        print("\n⚠️  You have subdirectories (backend/frontend) but files should be in root.")
        print("   Move all Python files to the root directory.")
    
    if missing:
        print(f"\n⚠️  Download the missing files from the corrected versions provided.")
    
    print("\n✓ Once all files are in the root directory, the imports should work.")
    print("\n" + "=" * 60)

if __name__ == "__main__":
    check_project_structure()
