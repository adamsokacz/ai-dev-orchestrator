"""COLMAP Structure from Motion functionality."""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

from .logging_util import log_event


@dataclass
class ColmapResult:
    """Result of COLMAP processing."""
    input_images: int
    output_model_path: Path
    text_model_path: Path
    binary_model_path: Path
    success: bool
    message: str
    processing_time: float


def _check_colmap_available() -> bool:
    """Check if COLMAP is available in the system."""
    try:
        result = subprocess.run(
            ["colmap", "--help"],
            capture_output=True,
            text=True,
            timeout=10
        )
        return result.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return False


def _run_colmap_automatic_reconstructor(
    workspace_path: Path,
    image_path: Path,
    output_path: Path,
    quality: str = "medium"
) -> Tuple[bool, str, float]:
    """Run COLMAP automatic reconstructor."""
    import time
    start_time = time.time()
    
    try:
        # Create workspace directory
        workspace_path.mkdir(parents=True, exist_ok=True)
        
        # Run COLMAP automatic reconstructor
        cmd = [
            "colmap", "automatic_reconstructor",
            "--workspace_path", str(workspace_path),
            "--image_path", str(image_path),
            "--quality", quality
        ]
        
        log_event("colmap_automatic_reconstructor_started", {
            "workspace_path": str(workspace_path),
            "image_path": str(image_path),
            "quality": quality
        })
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=3600,  # 1 hour timeout
            cwd=str(workspace_path)
        )
        
        processing_time = time.time() - start_time
        
        if result.returncode == 0:
            log_event("colmap_automatic_reconstructor_completed", {
                "workspace_path": str(workspace_path),
                "processing_time": processing_time
            })
            return True, "COLMAP automatic reconstruction completed successfully.", processing_time
        else:
            log_event("colmap_automatic_reconstructor_failed", {
                "workspace_path": str(workspace_path),
                "return_code": result.returncode,
                "stderr": result.stderr,
                "processing_time": processing_time
            })
            return False, f"COLMAP failed with return code {result.returncode}: {result.stderr}", processing_time
    
    except subprocess.TimeoutExpired:
        processing_time = time.time() - start_time
        log_event("colmap_automatic_reconstructor_timeout", {
            "workspace_path": str(workspace_path),
            "processing_time": processing_time
        })
        return False, f"COLMAP timed out after {processing_time:.1f} seconds", processing_time
    
    except Exception as e:
        processing_time = time.time() - start_time
        log_event("colmap_automatic_reconstructor_error", {
            "workspace_path": str(workspace_path),
            "error": str(e),
            "processing_time": processing_time
        })
        return False, f"COLMAP error: {str(e)}", processing_time


def _export_model_text(
    workspace_path: Path,
    output_path: Path
) -> Tuple[bool, str]:
    """Export COLMAP model in text format."""
    try:
        # Create output directory
        output_path.mkdir(parents=True, exist_ok=True)
        
        # Export text model
        cmd = [
            "colmap", "model_converter",
            "--input_path", str(workspace_path / "sparse" / "0"),
            "--output_path", str(output_path / "model.txt"),
            "--output_type", "TXT"
        ]
        
        log_event("colmap_export_text_started", {
            "workspace_path": str(workspace_path),
            "output_path": str(output_path)
        })
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300  # 5 minute timeout
        )
        
        if result.returncode == 0:
            log_event("colmap_export_text_completed", {
                "output_path": str(output_path)
            })
            return True, "Text model exported successfully."
        else:
            log_event("colmap_export_text_failed", {
                "return_code": result.returncode,
                "stderr": result.stderr
            })
            return False, f"Text export failed with return code {result.returncode}: {result.stderr}"
    
    except Exception as e:
        log_event("colmap_export_text_error", {
            "error": str(e)
        })
        return False, f"Text export error: {str(e)}"


def _export_model_binary(
    workspace_path: Path,
    output_path: Path
) -> Tuple[bool, str]:
    """Export COLMAP model in binary format."""
    try:
        # Create output directory
        output_path.mkdir(parents=True, exist_ok=True)
        
        # Export binary model
        cmd = [
            "colmap", "model_converter",
            "--input_path", str(workspace_path / "sparse" / "0"),
            "--output_path", str(output_path / "model.bin"),
            "--output_type", "BIN"
        ]
        
        log_event("colmap_export_binary_started", {
            "workspace_path": str(workspace_path),
            "output_path": str(output_path)
        })
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300  # 5 minute timeout
        )
        
        if result.returncode == 0:
            log_event("colmap_export_binary_completed", {
                "output_path": str(output_path)
            })
            return True, "Binary model exported successfully."
        else:
            log_event("colmap_export_binary_failed", {
                "return_code": result.returncode,
                "stderr": result.stderr
            })
            return False, f"Binary export failed with return code {result.returncode}: {result.stderr}"
    
    except Exception as e:
        log_event("colmap_export_binary_error", {
            "error": str(e)
        })
        return False, f"Binary export error: {str(e)}"


def _count_images(image_path: Path) -> int:
    """Count number of images in the directory."""
    if not image_path.exists() or not image_path.is_dir():
        return 0
    
    image_extensions = {'.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.tif'}
    count = 0
    
    for file_path in image_path.iterdir():
        if file_path.is_file() and file_path.suffix.lower() in image_extensions:
            count += 1
    
    return count


def _validate_image_directory(image_path: Path) -> Tuple[bool, str]:
    """Validate image directory for COLMAP processing."""
    if not image_path.exists():
        return False, "Image directory does not exist."
    
    if not image_path.is_dir():
        return False, "Image path is not a directory."
    
    image_count = _count_images(image_path)
    if image_count == 0:
        return False, "No images found in directory."
    
    if image_count < 2:
        return False, "At least 2 images are required for reconstruction."
    
    return True, f"Valid image directory with {image_count} images."


def run_colmap_reconstruction(
    image_path: Path,
    output_path: Path,
    quality: str = "medium"
) -> ColmapResult:
    """Run COLMAP automatic reconstruction on images."""
    
    # Check COLMAP availability
    if not _check_colmap_available():
        return ColmapResult(
            input_images=0,
            output_model_path=Path(),
            text_model_path=Path(),
            binary_model_path=Path(),
            success=False,
            message="COLMAP not available. Please install COLMAP.",
            processing_time=0.0
        )
    
    # Validate image directory
    is_valid, message = _validate_image_directory(image_path)
    if not is_valid:
        return ColmapResult(
            input_images=0,
            output_model_path=Path(),
            text_model_path=Path(),
            binary_model_path=Path(),
            success=False,
            message=message,
            processing_time=0.0
        )
    
    # Count images
    image_count = _count_images(image_path)
    
    # Create workspace path
    workspace_path = output_path / "colmap_workspace"
    
    # Run automatic reconstructor
    success, message, processing_time = _run_colmap_automatic_reconstructor(
        workspace_path, image_path, output_path, quality
    )
    
    if not success:
        return ColmapResult(
            input_images=image_count,
            output_model_path=Path(),
            text_model_path=Path(),
            binary_model_path=Path(),
            success=False,
            message=message,
            processing_time=processing_time
        )
    
    # Export models
    text_success, text_message = _export_model_text(workspace_path, output_path)
    binary_success, binary_message = _export_model_binary(workspace_path, output_path)
    
    # Determine overall success
    overall_success = text_success and binary_success
    if not overall_success:
        error_messages = []
        if not text_success:
            error_messages.append(f"Text export: {text_message}")
        if not binary_success:
            error_messages.append(f"Binary export: {binary_message}")
        final_message = f"Reconstruction completed but export failed: {'; '.join(error_messages)}"
    else:
        final_message = f"COLMAP reconstruction completed successfully. Processed {image_count} images in {processing_time:.1f} seconds."
    
    # Set output paths
    text_model_path = output_path / "model.txt" if text_success else Path()
    binary_model_path = output_path / "model.bin" if binary_success else Path()
    
    log_event("colmap_reconstruction_completed", {
        "input_images": image_count,
        "output_path": str(output_path),
        "text_model_path": str(text_model_path),
        "binary_model_path": str(binary_model_path),
        "success": overall_success,
        "processing_time": processing_time
    })
    
    return ColmapResult(
        input_images=image_count,
        output_model_path=workspace_path,
        text_model_path=text_model_path,
        binary_model_path=binary_model_path,
        success=overall_success,
        message=final_message,
        processing_time=processing_time
    )


def get_supported_qualities() -> List[str]:
    """Get list of supported COLMAP quality settings."""
    return ["low", "medium", "high", "extreme"]


def validate_colmap_installation() -> Tuple[bool, str]:
    """Validate COLMAP installation and availability."""
    if not _check_colmap_available():
        return False, "COLMAP not found. Please install COLMAP from https://colmap.github.io/"
    
    try:
        # Test COLMAP version
        result = subprocess.run(
            ["colmap", "--version"],
            capture_output=True,
            text=True,
            timeout=10
        )
        
        if result.returncode == 0:
            version = result.stdout.strip()
            return True, f"COLMAP available: {version}"
        else:
            return False, "COLMAP found but version check failed."
    
    except Exception as e:
        return False, f"COLMAP validation error: {str(e)}"

