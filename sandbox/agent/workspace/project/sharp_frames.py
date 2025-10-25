"""Sharp frames selection and deduplication functionality."""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

try:
    from PIL import Image, ImageStat
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    # Create dummy classes for testing without PIL
    class Image:  # type: ignore[misc]
        @staticmethod
        def open(path):  # type: ignore[misc]
            return None

    class ImageStat:  # type: ignore[misc]
        @staticmethod
        def new(image):  # type: ignore[misc]
            return None

from .logging_util import log_event
from .performance import OptimizedImageProcessor, get_global_monitor


@dataclass
class FrameAnalysis:
    """Analysis results for a single frame."""
    path: Path
    timestamp: float
    frame_number: int
    sharpness: float
    brightness: float
    contrast: float
    hash_value: str


@dataclass
class SharpFramesResult:
    """Result of sharp frames processing."""
    input_frames: int
    output_frames: int
    duplicates_removed: int
    keyframes_path: Path
    sidecar_path: Path
    success: bool
    message: str


def _check_pil_available() -> bool:
    """Check if PIL/Pillow is available."""
    return PIL_AVAILABLE


def _calculate_image_hash(image_path: Path) -> str:
    """Calculate a simple hash for image comparison."""
    try:
        if not PIL_AVAILABLE:
            return f"hash_{image_path.name}"
        
        with Image.open(image_path) as img:
            # Convert to grayscale and resize for faster comparison
            img_gray = img.convert('L').resize((32, 32))
            # Get pixel data as bytes
            pixel_data = img_gray.tobytes()
            # Simple hash based on pixel values
            hash_value = hash(pixel_data)
            return str(hash_value)
    except Exception:
        return f"hash_{image_path.name}"


def _calculate_sharpness(image_path: Path) -> float:
    """Calculate sharpness using Laplacian variance."""
    try:
        if not PIL_AVAILABLE:
            # Return a mock sharpness value for testing
            return float(hash(str(image_path)) % 1000) / 1000.0
        
        with Image.open(image_path) as img:
            # Convert to grayscale
            img_gray = img.convert('L')
            
            # Calculate Laplacian variance for sharpness
            import numpy as np
            
            # Convert to numpy array
            img_array = np.array(img_gray)
            
            # Apply Laplacian filter
            laplacian = np.array([[0, -1, 0], [-1, 4, -1], [0, -1, 0]])
            filtered = np.abs(np.convolve(img_array.flatten(), laplacian.flatten(), mode='valid'))
            
            # Return variance as sharpness measure
            return float(np.var(filtered))
    except Exception:
        return 0.0


def _calculate_brightness(image_path: Path) -> float:
    """Calculate average brightness of the image."""
    try:
        if not PIL_AVAILABLE:
            return 128.0  # Mock brightness value
        
        with Image.open(image_path) as img:
            stat = ImageStat.new(img)
            return float(stat.mean[0]) if stat.mean else 128.0
    except Exception:
        return 128.0


def _calculate_contrast(image_path: Path) -> float:
    """Calculate contrast of the image."""
    try:
        if not PIL_AVAILABLE:
            return 64.0  # Mock contrast value
        
        with Image.open(image_path) as img:
            stat = ImageStat.new(img)
            if stat.stddev:
                return float(stat.stddev[0])
            return 64.0
    except Exception:
        return 64.0


def _analyze_frame(frame_path: Path, timestamp: float, frame_number: int) -> FrameAnalysis:
    """Analyze a single frame and return analysis results."""
    sharpness = _calculate_sharpness(frame_path)
    brightness = _calculate_brightness(frame_path)
    contrast = _calculate_contrast(frame_path)
    hash_value = _calculate_image_hash(frame_path)
    
    return FrameAnalysis(
        path=frame_path,
        timestamp=timestamp,
        frame_number=frame_number,
        sharpness=sharpness,
        brightness=brightness,
        contrast=contrast,
        hash_value=hash_value
    )


def _remove_duplicates(frames: List[FrameAnalysis], threshold: float = 0.01) -> List[FrameAnalysis]:
    """Remove duplicate frames based on hash similarity."""
    if not frames:
        return frames
    
    # Sort by sharpness (highest first) to keep the sharpest version of duplicates
    frames_sorted = sorted(frames, key=lambda f: f.sharpness, reverse=True)
    
    unique_frames = []
    seen_hashes = set()
    
    for frame in frames_sorted:
        # Check if we've seen a similar hash
        is_duplicate = False
        for seen_hash in seen_hashes:
            # Simple similarity check (in real implementation, you'd use more sophisticated comparison)
            if abs(hash(frame.hash_value) - hash(seen_hash)) < threshold * 1000:
                is_duplicate = True
                break
        
        if not is_duplicate:
            unique_frames.append(frame)
            seen_hashes.add(frame.hash_value)
    
    return unique_frames


def _select_keyframes(frames: List[FrameAnalysis], max_frames: Optional[int] = None) -> List[FrameAnalysis]:
    """Select the best keyframes based on sharpness and other criteria."""
    if not frames:
        return frames
    
    # Sort by sharpness (highest first)
    frames_sorted = sorted(frames, key=lambda f: f.sharpness, reverse=True)
    
    # If max_frames is specified, limit the selection
    if max_frames and max_frames > 0:
        frames_sorted = frames_sorted[:max_frames]
    
    return frames_sorted


def _save_keyframes(frames: List[FrameAnalysis], output_dir: Path) -> Path:
    """Save keyframes to output directory."""
    output_dir.mkdir(parents=True, exist_ok=True)
    keyframes_dir = output_dir / "keyframes"
    keyframes_dir.mkdir(parents=True, exist_ok=True)
    
    for i, frame in enumerate(frames):
        # Copy frame to keyframes directory with new name
        new_name = f"keyframe_{i:06d}.png"
        new_path = keyframes_dir / new_name
        shutil.copy2(frame.path, new_path)
        
        # Update the frame path to the new location
        frame.path = new_path
    
    return keyframes_dir


def _create_sidecar(frames: List[FrameAnalysis], output_path: Path) -> None:
    """Create EXIF-like sidecar file with frame metadata."""
    sidecar_data = {
        "keyframes": [],
        "metadata": {
            "total_frames": len(frames),
            "processing_timestamp": None,  # Will be filled by logging
            "algorithm": "sharpness_based_selection"
        }
    }
    
    for frame in frames:
        frame_data = {
            "filename": frame.path.name,
            "timestamp": frame.timestamp,
            "frame_number": frame.frame_number,
            "sharpness": frame.sharpness,
            "brightness": frame.brightness,
            "contrast": frame.contrast,
            "hash": frame.hash_value
        }
        sidecar_data["keyframes"].append(frame_data)
    
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(sidecar_data, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
    
    log_event("sidecar_created", {
        "sidecar_path": str(output_path),
        "keyframes_count": len(frames)
    })


def process_sharp_frames(
    frame_map_path: Path,
    output_dir: Path,
    duplicate_threshold: float = 0.01,
    max_keyframes: Optional[int] = None,
    use_optimization: bool = True
) -> SharpFramesResult:
    """Process frames to select sharp keyframes and remove duplicates."""
    
    # Start performance monitoring
    monitor = get_global_monitor()
    operation_id = monitor.start_operation("sharp_frames_processing", {
        "frame_map_path": str(frame_map_path),
        "duplicate_threshold": duplicate_threshold,
        "use_optimization": use_optimization
    })
    
    try:
        # Load frame map first
        if not frame_map_path.exists():
            return SharpFramesResult(
                input_frames=0,
                output_frames=0,
                duplicates_removed=0,
                keyframes_path=Path(),
                sidecar_path=Path(),
                success=False,
                message="Frame map file does not exist."
            )
        
        # Check PIL availability
        if not _check_pil_available():
            return SharpFramesResult(
                input_frames=0,
                output_frames=0,
                duplicates_removed=0,
                keyframes_path=Path(),
                sidecar_path=Path(),
                success=False,
                message="PIL/Pillow not available. Please install Pillow."
            )
        
        try:
            with frame_map_path.open('r', encoding='utf-8') as f:
                frame_data = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            return SharpFramesResult(
                input_frames=0,
                output_frames=0,
                duplicates_removed=0,
                keyframes_path=Path(),
                sidecar_path=Path(),
                success=False,
                message=f"Failed to load frame map: {str(e)}"
            )
        
        if not frame_data:
            return SharpFramesResult(
                input_frames=0,
                output_frames=0,
                duplicates_removed=0,
                keyframes_path=Path(),
                sidecar_path=Path(),
                success=False,
                message="No frames found in frame map."
            )
        
        # Analyze all frames with optimization
        log_event("frame_analysis_started", {
            "total_frames": len(frame_data),
            "duplicate_threshold": duplicate_threshold,
            "optimization_used": use_optimization
        })
        
        if use_optimization:
            # Use optimized batch processing
            processor = OptimizedImageProcessor()
            frame_paths = [Path(frame_info["path"]) for frame_info in frame_data]
            batch_results = processor.process_images_batch(frame_paths, output_dir, "analyze")
            
            analyzed_frames = []
            for i, result in enumerate(batch_results):
                if result.get("success", False):
                    frame_info = frame_data[i]
                    analyzed_frames.append(FrameAnalysis(
                        path=Path(result["path"]),
                        timestamp=frame_info["timestamp"],
                        frame_number=frame_info["frame_number"],
                        sharpness=result["sharpness"],
                        brightness=result["brightness"],
                        contrast=result["contrast"],
                        hash_value=result.get("hash", f"hash_{i}")
                    ))
        else:
            # Use original sequential processing
            analyzed_frames = []
            for frame_info in frame_data:
                frame_path = Path(frame_info["path"])
                if frame_path.exists():
                    analysis = _analyze_frame(
                        frame_path,
                        frame_info["timestamp"],
                        frame_info["frame_number"]
                    )
                    analyzed_frames.append(analysis)
        
        if not analyzed_frames:
            return SharpFramesResult(
                input_frames=len(frame_data),
                output_frames=0,
                duplicates_removed=0,
                keyframes_path=Path(),
                sidecar_path=Path(),
                success=False,
                message="No valid frames found for analysis."
            )
        
        # Remove duplicates
        unique_frames = _remove_duplicates(analyzed_frames, duplicate_threshold)
        duplicates_removed = len(analyzed_frames) - len(unique_frames)
        
        log_event("duplicates_removed", {
            "original_count": len(analyzed_frames),
            "unique_count": len(unique_frames),
            "duplicates_removed": duplicates_removed
        })
        
        # Select keyframes
        keyframes = _select_keyframes(unique_frames, max_keyframes)
        
        # Save keyframes
        keyframes_dir = _save_keyframes(keyframes, output_dir)
        
        # Create sidecar file
        sidecar_path = output_dir / "keyframes_metadata.json"
        _create_sidecar(keyframes, sidecar_path)
        
        log_event("sharp_frames_completed", {
            "input_frames": len(analyzed_frames),
            "output_frames": len(keyframes),
            "duplicates_removed": duplicates_removed,
            "keyframes_dir": str(keyframes_dir),
            "sidecar_path": str(sidecar_path),
            "optimization_used": use_optimization
        })
        
        monitor.end_operation(operation_id, success=True)
        
        return SharpFramesResult(
            input_frames=len(analyzed_frames),
            output_frames=len(keyframes),
            duplicates_removed=duplicates_removed,
            keyframes_path=keyframes_dir,
            sidecar_path=sidecar_path,
            success=True,
            message=f"Successfully processed {len(keyframes)} keyframes from {len(analyzed_frames)} frames."
        )
        
    except Exception as e:
        monitor.end_operation(operation_id, success=False, error_message=str(e))
        raise


def validate_frame_map(frame_map_path: Path) -> Tuple[bool, str]:
    """Validate frame map file."""
    if not frame_map_path.exists():
        return False, "Frame map file does not exist."
    
    if not frame_map_path.is_file():
        return False, "Frame map path is not a file."
    
    try:
        with frame_map_path.open('r', encoding='utf-8') as f:
            frame_data = json.load(f)
        
        if not isinstance(frame_data, list):
            return False, "Frame map must be a list of frame objects."
        
        if not frame_data:
            return False, "Frame map is empty."
        
        # Check required fields
        for i, frame_info in enumerate(frame_data):
            if not isinstance(frame_info, dict):
                return False, f"Frame {i} is not a dictionary."
            
            required_fields = ["path", "timestamp", "frame_number"]
            for field in required_fields:
                if field not in frame_info:
                    return False, f"Frame {i} missing required field: {field}"
        
        return True, "Valid frame map file."
    
    except (json.JSONDecodeError, OSError) as e:
        return False, f"Failed to read frame map: {str(e)}"
