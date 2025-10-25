"""Video ingest and frame extraction functionality."""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .logging_util import log_event
from .performance import OptimizedVideoProcessor, get_global_monitor

# Supported video formats
SUPPORTED_FORMATS = {".mp4", ".mov", ".mkv"}


@dataclass
class VideoMetadata:
    """Video file metadata."""
    path: Path
    duration: float
    fps: float
    width: int
    height: int
    format: str
    codec: str


@dataclass
class FrameInfo:
    """Frame information with timestamp."""
    frame_number: int
    timestamp: float
    path: Path


@dataclass
class IngestResult:
    """Result of video ingest operation."""
    video_path: Path
    frames_extracted: int
    frame_map_path: Path
    metadata: VideoMetadata
    success: bool
    message: str


def _check_ffmpeg_available() -> bool:
    """Check if ffmpeg is available in the system."""
    try:
        result = subprocess.run(
            ["ffmpeg", "-version"],
            capture_output=True,
            text=True,
            timeout=10
        )
        return result.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return False


def _get_video_metadata(video_path: Path) -> Optional[VideoMetadata]:
    """Extract video metadata using ffprobe."""
    try:
        cmd = [
            "ffprobe",
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            str(video_path)
        ]
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode != 0:
            return None
        
        data = json.loads(result.stdout)
        
        # Find video stream
        video_stream = None
        for stream in data.get("streams", []):
            if stream.get("codec_type") == "video":
                video_stream = stream
                break
        
        if not video_stream:
            return None
        
        format_info = data.get("format", {})
        
        return VideoMetadata(
            path=video_path,
            duration=float(format_info.get("duration", 0)),
            fps=float(video_stream.get("r_frame_rate", "0/1").split("/")[0]) / 
                float(video_stream.get("r_frame_rate", "1/1").split("/")[1]) if "/" in str(video_stream.get("r_frame_rate", "0/1")) else 0,
            width=int(video_stream.get("width", 0)),
            height=int(video_stream.get("height", 0)),
            format=format_info.get("format_name", "unknown"),
            codec=video_stream.get("codec_name", "unknown")
        )
    
    except (json.JSONDecodeError, ValueError, subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return None


def _extract_frames(
    video_path: Path,
    output_dir: Path,
    frame_interval: float = 1.0
) -> List[FrameInfo]:
    """Extract frames from video at specified intervals."""
    frames = []
    output_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        # Extract frames using ffmpeg
        cmd = [
            "ffmpeg",
            "-i", str(video_path),
            "-vf", f"fps=1/{frame_interval}",
            "-vsync", "vfr",
            str(output_dir / "frame_%06d.png"),
            "-y"  # Overwrite existing files
        ]
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300  # 5 minute timeout
        )
        
        if result.returncode != 0:
            log_event("frame_extraction_failed", {
                "video_path": str(video_path),
                "error": result.stderr,
                "return_code": result.returncode
            })
            return frames
        
        # Find extracted frame files and create frame info
        frame_files = sorted(output_dir.glob("frame_*.png"))
        for i, frame_file in enumerate(frame_files):
            timestamp = i * frame_interval
            frames.append(FrameInfo(
                frame_number=i,
                timestamp=timestamp,
                path=frame_file
            ))
        
        log_event("frames_extracted", {
            "video_path": str(video_path),
            "frame_count": len(frames),
            "output_dir": str(output_dir)
        })
        
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError) as e:
        log_event("frame_extraction_error", {
            "video_path": str(video_path),
            "error": str(e)
        })
    
    return frames


def _save_frame_map(frames: List[FrameInfo], output_path: Path) -> None:
    """Save frame-timestamp mapping to JSON file."""
    frame_data = []
    for frame in frames:
        frame_data.append({
            "frame_number": frame.frame_number,
            "timestamp": frame.timestamp,
            "path": str(frame.path)
        })
    
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(frame_data, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
    
    log_event("frame_map_saved", {
        "output_path": str(output_path),
        "frame_count": len(frames)
    })


def ingest_video(
    video_path: Path,
    output_dir: Path,
    frame_interval: float = 1.0,
    use_optimization: bool = True
) -> IngestResult:
    """Ingest video file and extract frames with timestamps."""
    video_path = video_path.expanduser().resolve()
    
    # Start performance monitoring
    monitor = get_global_monitor()
    operation_id = monitor.start_operation("video_ingest", {
        "video_path": str(video_path),
        "frame_interval": frame_interval,
        "use_optimization": use_optimization
    })
    
    try:
        # Validate input
        if not video_path.exists():
            return IngestResult(
                video_path=video_path,
                frames_extracted=0,
                frame_map_path=Path(),
                metadata=VideoMetadata(video_path, 0, 0, 0, 0, "", ""),
                success=False,
                message="Video file does not exist."
            )
        
        if video_path.suffix.lower() not in SUPPORTED_FORMATS:
            return IngestResult(
                video_path=video_path,
                frames_extracted=0,
                frame_map_path=Path(),
                metadata=VideoMetadata(video_path, 0, 0, 0, 0, "", ""),
                success=False,
                message=f"Unsupported format. Supported: {', '.join(SUPPORTED_FORMATS)}"
            )
        
        # Check ffmpeg availability
        if not _check_ffmpeg_available():
            return IngestResult(
                video_path=video_path,
                frames_extracted=0,
                frame_map_path=Path(),
                metadata=VideoMetadata(video_path, 0, 0, 0, 0, "", ""),
                success=False,
                message="ffmpeg not available. Please install ffmpeg."
            )
        
        # Get video metadata
        metadata = _get_video_metadata(video_path)
        if not metadata:
            return IngestResult(
                video_path=video_path,
                frames_extracted=0,
                frame_map_path=Path(),
                metadata=VideoMetadata(video_path, 0, 0, 0, 0, "", ""),
                success=False,
                message="Failed to extract video metadata."
            )
        
        # Extract frames with optimization
        if use_optimization:
            processor = OptimizedVideoProcessor()
            frame_paths = processor.extract_frames_parallel(video_path, output_dir, frame_interval)
            frames = []
            for i, frame_path in enumerate(frame_paths):
                timestamp = i * frame_interval
                frames.append(FrameInfo(
                    frame_number=i,
                    timestamp=timestamp,
                    path=frame_path
                ))
        else:
            frames = _extract_frames(video_path, output_dir, frame_interval)
        
        if not frames:
            return IngestResult(
                video_path=video_path,
                frames_extracted=0,
                frame_map_path=Path(),
                metadata=metadata,
                success=False,
                message="No frames extracted."
            )
        
        # Save frame map
        frame_map_path = output_dir / "frame_map.json"
        _save_frame_map(frames, frame_map_path)
        
        log_event("video_ingest_completed", {
            "video_path": str(video_path),
            "frames_extracted": len(frames),
            "duration": metadata.duration,
            "fps": metadata.fps,
            "frame_map_path": str(frame_map_path),
            "optimization_used": use_optimization
        })
        
        monitor.end_operation(operation_id, success=True)
        
        return IngestResult(
            video_path=video_path,
            frames_extracted=len(frames),
            frame_map_path=frame_map_path,
            metadata=metadata,
            success=True,
            message=f"Successfully extracted {len(frames)} frames."
        )
        
    except Exception as e:
        monitor.end_operation(operation_id, success=False, error_message=str(e))
        raise


def get_supported_formats() -> set[str]:
    """Get list of supported video formats."""
    return SUPPORTED_FORMATS.copy()


def validate_video_file(video_path: Path) -> Tuple[bool, str]:
    """Validate if video file is supported and accessible."""
    video_path = video_path.expanduser().resolve()
    
    if not video_path.exists():
        return False, "File does not exist."
    
    if not video_path.is_file():
        return False, "Path is not a file."
    
    if video_path.suffix.lower() not in SUPPORTED_FORMATS:
        return False, f"Unsupported format. Supported: {', '.join(SUPPORTED_FORMATS)}"
    
    if not _check_ffmpeg_available():
        return False, "ffmpeg not available."
    
    return True, "Valid video file."

